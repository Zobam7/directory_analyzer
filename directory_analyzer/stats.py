from pathlib import Path
import heapq

filenames = [
    "data/phase1a/1.txt",
    "data/phase1a/2.py",
    "data/phase1a/3.txt", 
    "data/phase1a/4.py",
    "data/phase1a/5.txt",
]
def count_files(files):
  return len(files)

def count_extensions(files, show_top_extensions):
  files_extension = [Path(file).suffix if Path(file).suffix else "(no ext)" for file in files ]
  files_extension_count_obj = {}
  for file in files_extension:
    files_extension_count_obj[file] = files_extension_count_obj.get(file, 0) + 1
  
  sorted_files_extension_count_obj = dict(sorted(files_extension_count_obj.items(), key=lambda item: item[1], reverse=True))
  aggregate_extensions = dict(list(sorted_files_extension_count_obj.items())[:show_top_extensions])
  # print("lenngth",len(sorted_files_extension_count_obj), len(aggregate_extensions), len(files), len(files_extension_count_obj))
  others_ext_count = len(files) - sum(aggregate_extensions.values())
  if others_ext_count != 0:
    aggregate_extensions['others'] = others_ext_count
  return aggregate_extensions


def find_largest_files(files, limit=5):
  files_with_size = [(file, file.stat().st_size) for file in files]
  largest_files = heapq.nlargest(limit, files_with_size, key=lambda x: x[1])
  return largest_files