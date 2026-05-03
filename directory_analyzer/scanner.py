from pathlib import Path
import logging


logger = logging.getLogger(__name__)

def scan_directory(path: str, scan_subdirectories: bool, ignore_pattern=None, max_depth=3, current_depth=0):
  path_obj = Path(path)
  files = []
  no_of_error_files = 0
  if current_depth > max_depth:
    logger.debug(f"Max depth of {max_depth} reached at {path_obj}")
    return files, no_of_error_files
  
  try:
    for item in path_obj.iterdir():
      try:
        if item.is_file() and (not ignore_pattern or not any(item.match(pattern) for pattern in ignore_pattern)):
          files.append(item)
        elif item.is_dir() and scan_subdirectories:
          sub_files, sub_errors = scan_directory(item, scan_subdirectories=scan_subdirectories, ignore_pattern=ignore_pattern, max_depth=max_depth-1, current_depth=current_depth+1)
          files.extend(sub_files)
          no_of_error_files += sub_errors
          
      except (OSError, PermissionError):
        no_of_error_files += 1
        logger.warning(f"Unreadable: {item}")
      except Exception as e:
        logger.warning(f"An error occurred at file: {item}")
    logger.debug(f"Error found in {no_of_error_files} files")
  except (FileNotFoundError, NotADirectoryError) as e:
    logger.error(f"Critical scan failure: {e}")
    raise
  except Exception as e:
    print(f"An error occurred while scanning the directory: {e}")
    logger.error(f"An error occurred while scanning the directory: {e}")
    raise
      
  return files, no_of_error_files