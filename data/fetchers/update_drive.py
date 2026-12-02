import os
import re
import shutil
import time


def safe_makedirs(path, retries=5, delay=1.0):
    """Creates directory with retry logic to handle Windows virtual drive handle limits."""
    for i in range(retries):
        try:
            os.makedirs(path, exist_ok=True)
            return
        except OSError as e:
            if i == retries - 1:
                raise
            print(f"\n[Warning] OSError creating directory '{path}' ({e}). Retrying in {delay}s...")
            time.sleep(delay)


def safe_copy2(src, dst, retries=5, delay=1.0):
    """Copies file with parent folder creation and retry logic."""
    for i in range(retries):
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            return
        except OSError as e:
            if i == retries - 1:
                raise
            print(f"\n[Warning] OSError copying '{src}' -> '{dst}' ({e}). Retrying in {delay}s...")
            time.sleep(delay)


def copy_base_to_output(base_folder, output_folder, copy_everything=False, min_date=None):
    """
    Copies all folders and files from base_folder to output_folder.

    Parameters:
    ----------
    base_folder : str
        Source directory path.

    output_folder : str
        Destination directory path.

    copy_everything : bool, default=False
        False:
            - Skip files that already exist in output_folder.
        True:
            - Replace existing files in output_folder.

    min_date : str, optional
        Minimum date threshold (YYYY-MM-DD or DD/MM/YYYY). Subfolders/files with dates
        before min_date will be skipped.
    """

    start_time = time.time()

    if min_date:
        if "/" in min_date:
            parts = min_date.split("/")
            if len(parts) == 3:
                min_date = f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"

    # Ensure source exists
    if not os.path.exists(base_folder):
        raise FileNotFoundError(f"Base folder does not exist: {base_folder}")

    # Create output folder if not present
    safe_makedirs(output_folder)

    skipped = 0
    copied = 0
    replaced = 0

    # Walk through every folder/file in base_folder
    for root, dirs, files in os.walk(base_folder):

        if min_date:
            dirs[:] = [
                d for d in dirs
                if not (re.match(r"^\d{4}-\d{2}-\d{2}", d) and d[:10] < min_date)
            ]

        # Preserve folder structure
        relative_path = os.path.relpath(root, base_folder)
        destination_root = os.path.join(output_folder, relative_path)

        # Process files
        for file_name in files:

            if min_date and re.match(r"^\d{4}-\d{2}-\d{2}", file_name) and file_name[:10] < min_date:
                skipped += 1
                continue

            source_file = os.path.join(root, file_name)
            destination_file = os.path.join(destination_root, file_name)

            # If file exists
            if os.path.exists(destination_file):

                # Replace only if copy_everything=True
                if copy_everything:
                    safe_copy2(source_file, destination_file)
                    print(f"Replaced: {destination_file}")
                    replaced += 1

                else:
                    skipped += 1

            else:
                # Copy new file
                safe_copy2(source_file, destination_file)
                # print(f"Copied: {destination_file}")
                copied += 1

            if copied % 500 == 0 and copied > 0:
                print(f"\nCopied {copied} files...\n")

            if skipped % 1000 == 0 and skipped > 0:
                print(f"\tSkipped {skipped} files...")

    print(f"Copied: {copied} | Replaced: {replaced} | Skipped: {skipped}")

    end_time = time.time()

    total_time = end_time - start_time

    print(f"Time Taken: {total_time:.2f} seconds")

def index_options():

    # copying index options data to drive

    base_folder = r"data\storage\options\index"
    base_folder = r"D:\github\algorithmic-trading\data\storage\options\index"

    # base_folder = r"D:\github\algorithmic-trading\data\storage\options\index\2014-2024"

    # output_folder = "G:\\My Drive\\public\\paid\\options\\2014-2024"

    output_folder = "G:\\My Drive\\public\\paid\\data\\options\\index"

    print("\nCopying index options data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=False, min_date="2024-10-01")

def stock_options():

    # copying stock options data to drive

    base_folder = r"D:\github\algorithmic-trading\data\storage\options\stocks"
    output_folder = "G:\\My Drive\\public\\paid\\data\\options\\stocks"

    print("\nCopying stock options data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=False)

def equity():

    # copying equity data to drive

    base_folder = r"D:\github\algorithmic-trading\data\storage\equity\minute"
    output_folder = r"G:\My Drive\public\paid\data\equity\minute"

    print("\nCopying equity data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=True)

def fundamentals():

    # copying fundamentals data to drive

    base_folder = r"D:\github\algorithmic-trading\data\storage\fundamentals"
    output_folder = "G:\\My Drive\\public\\paid\\data\\fundamentals"

    print("\nCopying fundamentals data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=False)

def implied_volatility():

    # copying implied volatility data to drive

    base_folder = r"D:\github\algorithmic-trading\data\storage\implied volatility"
    output_folder = "G:\\My Drive\\public\\paid\\data\\implied volatility"

    print("\nCopying implied volatility data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=True)

def index_futures(copy_everything=False):

    # copying index futures data to drive

    base_folder = r"D:\github\algorithmic-trading\data\storage\futures\index"
    output_folder = r"G:\My Drive\public\paid\data\futures\index"

    print("\nCopying index futures data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=copy_everything)

def stock_futures(copy_everything=False):

    # copying stock futures data to drive

    base_folder = r"D:\github\algorithmic-trading\data\storage\futures\stocks"
    output_folder = r"G:\My Drive\public\paid\data\futures\stocks"

    print("\nCopying stock futures data to drive...")
    copy_base_to_output(base_folder, output_folder, copy_everything=copy_everything)

def futures(copy_everything=False):

    # copying all futures data to drive

    index_futures(copy_everything=copy_everything)
    stock_futures(copy_everything=copy_everything)



def main():

    # index_options()
    # stock_options()
    # index_futures()
    # stock_futures()
    equity()
    # fundamentals()
    # implied_volatility()

    return

if __name__ == "__main__":
    main()