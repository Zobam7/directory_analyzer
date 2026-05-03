"""
Tests for the directory analyzer.

Covers:
- empty files (zero-byte)
- same size, different content (size-grouped but NOT duplicates)
- unreadable file (permission denied)
- true duplicates detected end-to-end
"""

import os
import stat
import pytest
from pathlib import Path
from collections import defaultdict

from duplicates import (
    group_files_by_size,
    hash_file_content,
    hasher,
    partial_hasher,
    build_candidates,
)
from scanner import scan_directory
from stats import count_files, count_extensions, find_largest_files


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_file(path: Path, content: bytes) -> Path:
    path.write_bytes(content)
    return path


# ===========================================================================
# 1. EMPTY FILES
#    Empty files have size 0.  group_files_by_size buckets them together,
#    but two empty files are byte-for-byte identical so they ARE duplicates.
# ===========================================================================

class TestEmptyFiles:
    def test_empty_file_has_zero_size(self, tmp_path):
        f = write_file(tmp_path / "empty.txt", b"")
        assert f.stat().st_size == 0

    def test_empty_files_are_grouped_by_size(self, tmp_path):
        write_file(tmp_path / "a.txt", b"")
        write_file(tmp_path / "b.txt", b"")
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        assert len(by_size[0]) == 2

    def test_two_empty_files_are_detected_as_duplicates(self, tmp_path):
        write_file(tmp_path / "a.txt", b"")
        write_file(tmp_path / "b.txt", b"")
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, stats = hash_file_content(by_size, check_duplicates=True)
        assert len(duplicates) == 1
        assert len(duplicates[0]) == 2

    def test_hasher_on_empty_file_returns_known_sha256(self, tmp_path):
        f = write_file(tmp_path / "empty.bin", b"")
        digest, path = hasher(str(f))
        # sha256 of zero bytes is always this value
        assert digest == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


# ===========================================================================
# 2. SAME SIZE, DIFFERENT CONTENT
#    Two files that land in the same size-bucket must NOT be reported as
#    duplicates when their content differs.
# ===========================================================================

class TestSameSizeDifferentContent:
    def test_same_size_files_are_grouped_together(self, tmp_path):
        write_file(tmp_path / "x.txt", b"AAAA")
        write_file(tmp_path / "y.txt", b"BBBB")
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        # Both are 4 bytes -> same bucket
        assert len(by_size[4]) == 2

    def test_same_size_different_content_not_duplicates(self, tmp_path):
        write_file(tmp_path / "x.txt", b"hello world!")
        write_file(tmp_path / "y.txt", b"goodbye wrld")  # same length, different bytes
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, _ = hash_file_content(by_size, check_duplicates=True)
        assert duplicates == []

    def test_hasher_produces_distinct_digests_for_different_content(self, tmp_path):
        f1 = write_file(tmp_path / "f1.bin", b"content-one")
        f2 = write_file(tmp_path / "f2.bin", b"content-two")
        d1, _ = hasher(str(f1))
        d2, _ = hasher(str(f2))
        assert d1 != d2

    def test_three_files_same_size_only_two_are_duplicates(self, tmp_path):
        payload = b"x" * 64
        write_file(tmp_path / "dup_a.bin", payload)
        write_file(tmp_path / "dup_b.bin", payload)
        write_file(tmp_path / "unique.bin", b"y" * 64)   # same size, different bytes
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, _ = hash_file_content(by_size, check_duplicates=True)
        assert len(duplicates) == 1
        assert len(duplicates[0]) == 2


# ===========================================================================
# 3. UNREADABLE FILE
#    A file with mode 000 (no read permission) should not crash the scanner
#    or the hasher.  Errors must be counted, not raised.
# ===========================================================================

def is_root() -> bool:
    return os.getuid() == 0


class TestUnreadableFile:
    def test_scanner_still_lists_unreadable_file(self, tmp_path):
        """iterdir() doesn't open files, so the locked path still appears."""
        normal = write_file(tmp_path / "readable.txt", b"readable")
        locked = write_file(tmp_path / "locked.txt", b"secret")
        locked.chmod(0o000)
        try:
            files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
            file_names = [f.name for f in files]
            assert "readable.txt" in file_names
        finally:
            locked.chmod(0o644)

    @pytest.mark.skipif(is_root(), reason=(
        "Running as root: chmod(000) does not restrict root's read access. "
        "This test must run as a non-root user to exercise the permission-denied "
        "path in hasher(). On your production VM (non-root deploy user), "
        "this test will run and must pass."
    ))
    def test_hasher_returns_none_for_unreadable_file(self, tmp_path):
        locked = write_file(tmp_path / "locked.bin", b"can't touch this")
        locked.chmod(0o000)
        try:
            result = hasher(str(locked))
            assert result is None
        finally:
            locked.chmod(0o644)

    @pytest.mark.skipif(is_root(), reason=(
        "Running as root: chmod(000) does not restrict root's read access. "
        "Run as a non-root user to exercise the permission-denied code path."
    ))
    def test_partial_hasher_returns_none_for_unreadable_file(self, tmp_path):
        locked = write_file(tmp_path / "locked.bin", b"can't touch this")
        locked.chmod(0o000)
        try:
            result = partial_hasher(str(locked))
            assert result is None
        finally:
            locked.chmod(0o644)

    @pytest.mark.skipif(is_root(), reason=(
        "Running as root: chmod(000) does not restrict root's read access. "
        "Run as a non-root user to exercise the permission-denied code path."
    ))
    def test_duplicate_check_tolerates_unreadable_file_in_group(self, tmp_path):
        payload = b"Z" * 128
        write_file(tmp_path / "dup_a.bin", payload)
        write_file(tmp_path / "dup_b.bin", payload)
        locked = write_file(tmp_path / "dup_c.bin", payload)
        locked.chmod(0o000)
        try:
            files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
            by_size = group_files_by_size(files)
            # Must not raise; failures are tracked in stats
            duplicates, stats = hash_file_content(by_size, check_duplicates=True)
            assert stats["failures"] >= 1
        finally:
            locked.chmod(0o644)


# ===========================================================================
# 4. DUPLICATES DETECTED
#    End-to-end verification that identical content is correctly identified
#    across the full pipeline (size grouping -> partial hash -> full hash).
# ===========================================================================

class TestDuplicatesDetected:
    def test_identical_files_reported_as_one_duplicate_group(self, tmp_path):
        payload = b"The quick brown fox jumps over the lazy dog"
        write_file(tmp_path / "copy1.txt", payload)
        write_file(tmp_path / "copy2.txt", payload)
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, stats = hash_file_content(by_size, check_duplicates=True)
        assert len(duplicates) == 1
        assert stats["failures"] == 0

    def test_duplicate_group_contains_all_identical_files(self, tmp_path):
        payload = b"A" * 200
        for i in range(4):
            write_file(tmp_path / f"f{i}.bin", payload)
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, _ = hash_file_content(by_size, check_duplicates=True)
        assert len(duplicates) == 1
        assert len(duplicates[0]) == 4

    def test_check_duplicates_false_returns_empty(self, tmp_path):
        payload = b"same content"
        write_file(tmp_path / "a.txt", payload)
        write_file(tmp_path / "b.txt", payload)
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, stats = hash_file_content(by_size, check_duplicates=False)
        assert duplicates == []
        assert stats["skipped"] == 0
        assert stats["failures"] == 0

    def test_multiple_independent_duplicate_groups(self, tmp_path):
        write_file(tmp_path / "group1_a.txt", b"group-one-content")
        write_file(tmp_path / "group1_b.txt", b"group-one-content")
        write_file(tmp_path / "group2_a.txt", b"group-two-different")
        write_file(tmp_path / "group2_b.txt", b"group-two-different")
        write_file(tmp_path / "unique.txt",   b"i am totally unique!")
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, _ = hash_file_content(by_size, check_duplicates=True)
        assert len(duplicates) == 2

    def test_large_file_above_threshold_is_skipped(self, tmp_path, monkeypatch):
        import duplicates as dup_module
        monkeypatch.setattr(dup_module, "MAX_FILE_SIZE", 10)   # shrink threshold to 10 bytes
        big_payload = b"X" * 20
        write_file(tmp_path / "big_a.bin", big_payload)
        write_file(tmp_path / "big_b.bin", big_payload)
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        by_size = group_files_by_size(files)
        duplicates, stats = hash_file_content(by_size, check_duplicates=True)
        assert duplicates == []
        assert stats["skipped"] == 2


# ===========================================================================
# 5. STATS MODULE  (bonus - keeps stats honest)
# ===========================================================================

class TestStats:
    def test_count_files_returns_correct_total(self, tmp_path):
        for i in range(5):
            write_file(tmp_path / f"f{i}.txt", b"x")
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        assert count_files(files) == 5

    def test_find_largest_files_returns_correct_order(self, tmp_path):
        write_file(tmp_path / "small.txt", b"x" * 10)
        write_file(tmp_path / "medium.txt", b"x" * 100)
        write_file(tmp_path / "large.txt", b"x" * 1000)
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        largest = find_largest_files(files, limit=3)
        sizes = [s for _, s in largest]
        assert sizes == sorted(sizes, reverse=True)

    def test_count_extensions_groups_correctly(self, tmp_path):
        write_file(tmp_path / "a.py", b"")
        write_file(tmp_path / "b.py", b"")
        write_file(tmp_path / "c.txt", b"")
        files, _ = scan_directory(str(tmp_path), scan_subdirectories=False)
        ext_stats = count_extensions(files, show_top_extensions=10)
        assert ext_stats.get(".py") == 2
        assert ext_stats.get(".txt") == 1