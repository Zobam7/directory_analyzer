from collections import defaultdict
from pathlib import PosixPath, Path
import hashlib
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from rich.progress import track
from rich_console import console

logger = logging.getLogger(__name__)

test_files = list(Path('/Users/zobam/Documents/figbox-backend-3.0').glob('**/*.*'))

MAX_FILE_SIZE = 100 * 1024 * 1024

def group_files_by_size(files):
  files_by_size = defaultdict(list)
  for file in files:
    size = file.stat().st_size
    files_by_size[size].append(str(file))
  
  return files_by_size

# print(group_files_by_size(test_files))

def hasher(file_path):
  try:
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
      while chunk := f.read(65536):
        sha256.update(chunk)
    digest = sha256.hexdigest()
    return (digest, file_path)
  except Exception as e:
    logger.error(f"Error hashing {file_path}: {e}")
    return None
  
def partial_hasher(file_path):
  try:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as file:
      data = file.read(4000)  # Read the first 1MB
      sha256.update(data)
    digest = sha256.hexdigest()
    return (digest, file_path)
  except Exception as e:
    logger.error(f"Error hashing {file_path}: {e}")
    return None
  

def build_candidates(files):
  files_to_hash_partially = []
  full_hash_candidates = []
  direct_full_hash_candidates = 0
  skipped_count = 0
  
  for file_size, file_groups in track(files.items(), description="[cyan]Organizing files for hashing", console=console):
    if len(file_groups) < 2:
      continue
    
    if file_size > MAX_FILE_SIZE:
      skipped_count+= len(file_groups)
      # logger.warning(f"Skipping potential duplicates for size {file_size}: Files too large.")
      logger.warning(f"Skipping {len(file_groups)} files of size {file_size} bytes: File size exceeds threshold for duplicate checking. Files: {file_groups}")
      continue
    elif file_size <= 4000:
      full_hash_candidates.extend(file_groups)
      direct_full_hash_candidates += len(file_groups)
      continue
    else:
      files_to_hash_partially.extend(file_groups)
  
  return files_to_hash_partially, full_hash_candidates, direct_full_hash_candidates, skipped_count

def run_partial_hash_stage(executor, files_to_hash_partially, path_to_size):
  failures_count = 0
  partial_results = list(executor.map(partial_hasher, files_to_hash_partially))
  partial_map = defaultdict(list)
  for res in track(partial_results, description="[cyan]Running partial hashing", console=console):
    if res: 
      size = path_to_size[res[1]]
      partial_map[(size, res[0])].append(res[1])
    else: failures_count+=1
    
  # print(f"Partial-hash large files: {len(files_to_hash_partially)}")
  logger.debug(f"Partial hash stage completed. {len(files_to_hash_partially)} files processed, {failures_count} failures.")
      
  return partial_map, failures_count

def run_full_hash_stage(executor, full_hash_candidates):
  failure_count = 0
  final_results = list(executor.map(hasher, full_hash_candidates))
  
  final_map = defaultdict(list)
  for res in track(final_results, description="[cyan]Running full hashing", console=console):
    if res: final_map[res[0]].append(res[1])
    else: failure_count+=1
    
  return final_map, failure_count


def hash_file_content(files, check_duplicates=False, max_workers = 4):
  logger.debug(f"Total files grouped by size: {sum(len(g) for g in files.values())}")
  logger.debug(f"Starting duplicate check with {max_workers} threads. Total candidate files: {sum(len(group) for group in files.values() if len(group) > 1)}")
  # print(f"Total files discovered: {sum(len(g) for g in files.values())}")
  # print(f"Candidate duplicate files by size: {sum(len(group) for group in files.values() if len(group) > 1)}")
  if not check_duplicates:
    logger.debug("Duplicate check skipped by user.")
    return [], {"skipped": 0, "failures": 0}
  
  stats = {"skipped" : 0, "failures": 0}
  duplicate_files = []
  
  files_to_hash_partially, full_hash_candidates, direct_full_hash_candidates, skipped_count = build_candidates(files)
  stats["skipped"]+= skipped_count
    
  # print(f"Direct full-hash small files: {direct_full_hash_candidates}")
  path_to_size = {path: size for size, paths in files.items() for path in paths}
  with ThreadPoolExecutor(max_workers=max_workers) as executor:
    partial_map, failures_count = run_partial_hash_stage(executor, files_to_hash_partially, path_to_size)
    stats["failures"]+=failures_count

    for paths in partial_map.values():
      if len(paths) > 1:
        full_hash_candidates.extend(paths)
        
    # print(f"Survivors after partial stage: {len(full_hash_candidates)}")
    
    final_map, failure_count = run_full_hash_stage(executor, full_hash_candidates)
    stats["failures"]+=failure_count
    logger.debug(f"Final hash stage completed. {len(full_hash_candidates)} files processed, {stats['failures']} failures.")

  duplicate_files = [paths for paths in track(final_map.values(), description="[cyan]Checking for duplicates", console=console) if len(paths) > 1]
  logger.debug(f"Duplicate check completed. {len(duplicate_files)} duplicate groups found.")
  # print(f"Final duplicate groups: {len(duplicate_files)}")
  return duplicate_files, stats

# f = group_files_by_size(test_files)
# for workers in [1, 2, 4, 8, 16]:
#   start = time.perf_counter()
#   duplicates = hash_file_content(f, check_duplicates=False, max_workers=workers)
#   end = time.perf_counter()

#   print(f"{workers} threads → {end - start:.2f} seconds")


# print(duplicates)
# print(f"Sequential time: {end - start:.2f} seconds")