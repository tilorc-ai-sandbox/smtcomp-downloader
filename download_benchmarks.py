#!/usr/bin/env python3
"""
SMT-COMP Benchmark Downloader
Downloads and extracts specific benchmark files for QF_UF and QF_LRA logics 
from SMT-COMP GitHub selection lists and the cumulative Zenodo SMT-LIB 2024 releases.
"""

import os
import sys
import argparse
import urllib.request
import urllib.parse
import urllib.error
import subprocess
import csv
import tarfile
import io
import time
import tempfile
import shutil

# Official SMT-COMP GitHub repository raw URL prefix
GITHUB_RAW_PREFIX = "https://raw.githubusercontent.com/SMT-COMP/smt-comp/master"

# Zenodo record IDs for cumulative SMT-LIB 2024 releases
ZENODO_RECORDS = {
    "non-incremental": "11061097",
    "incremental": "11186591"
}

def log(msg):
    """Print a timed log message to stdout."""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)

def build_opener(proxy_url=None):
    """Build a urllib opener, optionally configured with an HTTP proxy."""
    if proxy_url:
        log(f"Configuring HTTP proxy: {proxy_url}")
        proxy_handler = urllib.request.ProxyHandler({'http': proxy_url, 'https': proxy_url})
        opener = urllib.request.build_opener(proxy_handler)
    else:
        opener = urllib.request.build_opener()
    return opener

def fetch_url(url, opener, user_agent, delay=1.0, retries=3):
    """Fetch URL contents with retries, delay, and User-Agent header."""
    req = urllib.request.Request(url)
    if user_agent:
        req.add_header("User-Agent", user_agent)
    
    for attempt in range(1, retries + 1):
        if delay > 0:
            time.sleep(delay)
        try:
            log(f"Fetching: {url} (Attempt {attempt}/{retries})")
            with opener.open(req) as response:
                return response.read()
        except urllib.error.URLError as e:
            log(f"Error fetching {url}: {e}")
            if attempt == retries:
                raise
            time.sleep(delay * attempt * 2) # Exponential backoff

def download_file_to_path(url, dest_path, opener, user_agent, delay=1.0, retries=3):
    """Download a URL to a specific file path with retries, delay, and progress monitoring."""
    req = urllib.request.Request(url)
    if user_agent:
        req.add_header("User-Agent", user_agent)
    
    for attempt in range(1, retries + 1):
        if delay > 0:
            time.sleep(delay)
        try:
            log(f"Downloading: {url} to {dest_path} (Attempt {attempt}/{retries})")
            with opener.open(req) as response:
                total_size = response.headers.get('Content-Length')
                if total_size:
                    total_size = int(total_size)
                
                downloaded = 0
                block_size = 1024 * 64 # 64 KB
                
                with open(dest_path, 'wb') as f:
                    while True:
                        buffer = response.read(block_size)
                        if not buffer:
                            break
                        f.write(buffer)
                        downloaded += len(buffer)
                        if total_size:
                            percent = (downloaded / total_size) * 100
                            # Print progress periodically
                            if downloaded % (block_size * 20) == 0 or downloaded == total_size:
                                print(f"\rProgress: {downloaded}/{total_size} bytes ({percent:.1f}%)", end="", flush=True)
                print() # Newline after progress
                return
        except urllib.error.URLError as e:
            log(f"Error downloading {url}: {e}")
            if os.path.exists(dest_path):
                os.remove(dest_path)
            if attempt == retries:
                raise
            time.sleep(delay * attempt * 2)

def parse_selection_2020(opener, user_agent, delay=1.0):
    """Download and parse selection lists for SMT-COMP 2020."""
    selection_files = [
        "benchmark_selection_single_query_2020.tar.xz",
        "benchmark_selection_incremental_2020.tar.xz",
        "benchmark_selection_model_validation_2020.tar.xz",
        "benchmark_selection_unsat_core_2020.tar.xz"
    ]
    
    selected_paths = set()
    
    with tempfile.TemporaryDirectory() as tmpdir:
        for filename in selection_files:
            url = f"{GITHUB_RAW_PREFIX}/2020/prep/selection/final/{filename}"
            local_xz = os.path.join(tmpdir, filename)
            try:
                download_file_to_path(url, local_xz, opener, user_agent, delay=delay)
                
                log(f"Extracting and parsing selection list: {filename}")
                with tarfile.open(local_xz, "r:xz") as tar:
                    for member in tar.getmembers():
                        if member.isfile():
                            f = tar.extractfile(member)
                            if f:
                                content = f.read().decode('utf-8', errors='ignore')
                                for line in content.splitlines():
                                    line = line.strip()
                                    if not line:
                                        continue
                                    # Normalise path: strip leading slash
                                    path = line.lstrip('/')
                                    parts = [p for p in path.split('/') if p]
                                    if len(parts) >= 2:
                                        # parts[0] is non-incremental / incremental
                                        # parts[1] is the logic (e.g. QF_UF, QF_LRA)
                                        if parts[1] in ("QF_UF", "QF_LRA"):
                                            selected_paths.add(path)
            except Exception as e:
                log(f"Failed to process 2020 selection file {filename}: {e}")
                log("Continuing with other selection files...")
                
    return selected_paths

def parse_selection_2014(opener, user_agent, delay=1.0):
    """Download and parse results/selection CSV for SMT-COMP 2014."""
    filename = "combined.tar.xz"
    url = f"{GITHUB_RAW_PREFIX}/2014/csv/{filename}"
    
    selected_paths = set()
    
    with tempfile.TemporaryDirectory() as tmpdir:
        local_xz = os.path.join(tmpdir, filename)
        try:
            download_file_to_path(url, local_xz, opener, user_agent, delay=delay)
            
            log("Extracting and parsing 2014 results/selection CSV...")
            with tarfile.open(local_xz, "r:xz") as tar:
                for member in tar.getmembers():
                    if member.name.endswith(".csv"):
                        f = tar.extractfile(member)
                        if f:
                            # Wrap in TextIOWrapper for CSV reader
                            reader = csv.reader(io.TextIOWrapper(f, encoding='utf-8', errors='ignore'))
                            for row in reader:
                                if len(row) >= 2:
                                    path = row[1].strip().lstrip('/')
                                    # Paths in 2014 CSV are like QF_UF/eq_diamond/... (no non-incremental prefix)
                                    # Since QF_UF and QF_LRA in 2014 are Main Track (non-incremental),
                                    # we map them to non-incremental.
                                    if path.startswith("QF_UF/") or path.startswith("QF_LRA/"):
                                        full_path = f"non-incremental/{path}"
                                        selected_paths.add(full_path)
        except Exception as e:
            log(f"Failed to process 2014 selection: {e}")
            raise
            
    return selected_paths

def extract_group_benchmarks(dest_dir, btype, logic, paths, limit, opener, user_agent, delay=1.0, retries=3):
    """Stream and extract selected benchmarks for a specific type and logic from Zenodo."""
    rec_id = ZENODO_RECORDS.get(btype)
    if not rec_id:
        log(f"Unknown benchmark type: {btype}")
        return
        
    url = f"https://zenodo.org/api/records/{rec_id}/files/{logic}.tar.zst/content"
    
    # Check if files already exist
    missing_paths = []
    for p in paths:
        local_file = os.path.join(dest_dir, p)
        if not os.path.exists(local_file) or os.path.getsize(local_file) == 0:
            missing_paths.append(p)
            
    if not missing_paths:
        log(f"All {len(paths)} files for {btype}/{logic} are already present. Skipping download.")
        return
        
    if limit and len(missing_paths) > limit:
        log(f"Limiting download to first {limit} missing files (out of {len(missing_paths)}).")
        missing_paths = missing_paths[:limit]
        
    log(f"Processing {btype}/{logic}: {len(missing_paths)} files need download/extraction.")
    
    # Write the list of paths to extract to a temporary file for tar
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as list_file:
        for p in missing_paths:
            list_file.write(f"{p}\n")
        list_file_path = list_file.name

    # Set up the tar process to receive the streamed archive on stdin
    tar_cmd = ["tar", "--use-compress-program=zstd", "-x", "-f", "-", "-C", dest_dir, "-T", list_file_path]
    
    success = False
    for attempt in range(1, retries + 1):
        if delay > 0:
            time.sleep(delay)
            
        tar_proc = None
        try:
            log(f"Streaming Zenodo archive: {url} (Attempt {attempt}/{retries})")
            
            # Start tar subprocess
            tar_proc = subprocess.Popen(
                tar_cmd, 
                stdin=subprocess.PIPE, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE
            )
            
            req = urllib.request.Request(url)
            if user_agent:
                req.add_header("User-Agent", user_agent)
            
            try:
                with opener.open(req) as response:
                    total_size = response.headers.get('Content-Length')
                    if total_size:
                        total_size = int(total_size)
                        
                    downloaded = 0
                    block_size = 1024 * 64 # 64 KB
                    
                    while True:
                        chunk = response.read(block_size)
                        if not chunk:
                            break
                        tar_proc.stdin.write(chunk)
                        downloaded += len(chunk)
                        
                        if total_size:
                            percent = (downloaded / total_size) * 100
                            if downloaded % (block_size * 20) == 0 or downloaded == total_size:
                                print(f"\rStreaming progress: {downloaded}/{total_size} bytes ({percent:.1f}%)", end="", flush=True)
                    print() # Newline after progress
            except (BrokenPipeError, ConnectionResetError, OSError, ValueError) as write_err:
                print() # Newline after progress
                log(f"Stream writing stopped (tar may have finished early): {write_err}")
                
            try:
                tar_proc.stdin.close()
            except Exception:
                pass
            tar_proc.stdin = None
            stdout, stderr = tar_proc.communicate()
            
            # Verify extracted files
            still_missing = []
            for p in missing_paths:
                local_file = os.path.join(dest_dir, p)
                if not os.path.exists(local_file) or os.path.getsize(local_file) == 0:
                    still_missing.append(p)
                    
            if len(still_missing) == 0:
                log(f"Successfully extracted all requested files for {btype}/{logic}!")
                success = True
                break
            elif len(still_missing) < len(missing_paths):
                log(f"Partially extracted: {len(missing_paths) - len(still_missing)} files extracted, {len(still_missing)} still missing.")
                # We count this as success if most files got extracted (some might be missing in Zenodo releases)
                success = True
                break
            else:
                log(f"Tar execution completed but no files were extracted. Stderr: {stderr.decode('utf-8', errors='ignore')}")
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            log(f"Error during stream extraction: {e}")
            if tar_proc and tar_proc.poll() is None:
                tar_proc.terminate()
        finally:
            if os.path.exists(list_file_path):
                os.remove(list_file_path)
                
    if not success:
        log(f"ERROR: Failed to extract benchmarks for {btype}/{logic} after {retries} attempts.")

def download_paper(dest_dir, opener, user_agent, delay=1.0):
    """Download the SMT 2025 competition paper PDF to the destination directory."""
    url = "https://schurr.io/pubs/smt2025.pdf"
    dest_path = os.path.join(dest_dir, "smt2025.pdf")
    if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
        log(f"SMT 2025 paper already present at {dest_path}. Skipping.")
        return
    try:
        download_file_to_path(url, dest_path, opener, user_agent, delay=delay)
        log(f"SMT 2025 paper saved to {dest_path}")
    except Exception as e:
        log(f"Warning: Could not download SMT 2025 paper: {e}")

def main():
    parser = argparse.ArgumentParser(description="SMT-COMP Benchmark Downloader")
    parser.add_argument("--year", required=True, choices=["2014", "2020"], help="SMT-COMP Competition Year")
    parser.add_argument("--dest", required=True, help="Destination directory for benchmarks")
    parser.add_argument("--proxy", help="Optional HTTP/HTTPS proxy URL (e.g. http://127.0.0.1:8080)")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay in seconds between HTTP requests (default: 1.0)")
    parser.add_argument("--limit", type=int, help="Limit the number of files downloaded per logic group (useful for testing)")
    parser.add_argument("--user-agent", default=None, help="Custom User-Agent header (default: None, letting urllib use its default)")
    
    args = parser.parse_args()
    
    dest_dir = os.path.abspath(args.dest)
    os.makedirs(dest_dir, exist_ok=True)
    
    log(f"Starting SMT-COMP Benchmark Downloader for Year {args.year}")
    log(f"Destination folder: {dest_dir}")
    
    opener = build_opener(args.proxy)
    
    # 1. Fetch and parse selection list
    log(f"Fetching selection lists for year {args.year}...")
    if args.year == "2020":
        selected_paths = parse_selection_2020(opener, args.user_agent, args.delay)
    else: # 2014
        selected_paths = parse_selection_2014(opener, args.user_agent, args.delay)
        
    log(f"Total unique benchmark paths selected: {len(selected_paths)}")
    
    # 2. Group by type (non-incremental/incremental) and logic (QF_UF/QF_LRA)
    groups = {}
    for path in selected_paths:
        parts = [p for p in path.split('/') if p]
        if len(parts) >= 2:
            btype = parts[0]
            logic = parts[1]
            if btype in ("non-incremental", "incremental") and logic in ("QF_UF", "QF_LRA"):
                groups.setdefault((btype, logic), []).append(path)
                
    log("Groups found:")
    for (btype, logic), paths in sorted(groups.items()):
        log(f"  - {btype}/{logic}: {len(paths)} benchmarks")
        
    # 3. Stream and extract logic archives from Zenodo
    for (btype, logic), paths in sorted(groups.items()):
        log(f"Processing group: {btype}/{logic}")
        extract_group_benchmarks(
            dest_dir=dest_dir,
            btype=btype,
            logic=logic,
            paths=paths,
            limit=args.limit,
            opener=opener,
            user_agent=args.user_agent,
            delay=args.delay
        )

    # 4. Download the SMT 2025 competition paper
    log("Downloading SMT 2025 competition paper...")
    download_paper(dest_dir, opener, args.user_agent, args.delay)

    log("SMT-COMP Benchmark Downloader execution finished.")

if __name__ == "__main__":
    main()
