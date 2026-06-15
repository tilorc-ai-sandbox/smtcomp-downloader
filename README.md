# SMT-COMP Benchmark Downloader

A command-line tool written in Python to selectively stream and extract competition benchmarks for **QF_UF** (Quantifier Free Uninterpreted Functions) and **QF_LRA** (Quantifier Free Linear Real Arithmetic) logics for years **2014** and **2020**.

This tool retrieves the official benchmark selection lists (or competition results) from the SMT-COMP GitHub repository, maps the benchmarks to the cumulative **Zenodo SMT-LIB 2024 releases**, and streams the compressed archives, selectively extracting only the required benchmarks to your destination folder.

## Key Features

- **Selective Streaming Extraction**: Streams the large Zenodo `.tar.zst` logic archives and pipes them directly to `tar` with list files, extracting *only* the selected benchmarks. This avoids downloading multi-gigabyte files to disk before extraction.
- **Support for 2014 and 2020**: Retrieves lists from SMT-COMP 2020 (parsing selection files) and SMT-COMP 2014 (parsing results CSV files) and normalizes paths.
- **Resumable Downloads**: Automatically checks for existing files in the destination directory and skips them.
- **Rate-Limiting**: Configurable delay between network requests to prevent triggering Web Application Firewall (WAF) blocks.
- **HTTP Proxy Support**: Configurable proxy settings for downloading behind corporate firewalls or VPNs.
- **Zero Python Dependencies**: Written entirely in Python standard library modules.

---

## Prerequisites

Before running the script, ensure you have the following installed on your system:

1. **Python 3.x**
2. **tar** (GNU tar version supporting zstd decompression, or zstd CLI tool installed)
3. **zstd** command-line compression tool

To install `zstd` on Debian/Ubuntu:
```bash
sudo apt-get update
sudo apt-get install zstd
```

---

## Usage

Run the script using `python3 download_benchmarks.py` with the following command-line options:

```bash
python3 download_benchmarks.py --year {2014,2020} --dest DEST [OPTIONS]
```

### Options

| Argument | Description | Default |
|---|---|---|
| `--year` | **Required**. Competition year to download. Supports `2014` and `2020`. | None |
| `--dest` | **Required**. Path to the destination directory to extract the benchmarks. | None |
| `--proxy` | Optional HTTP/HTTPS proxy URL (e.g., `http://127.0.0.1:8080`). | None |
| `--delay` | Delay in seconds between successive HTTP requests to avoid rate limits. | `1.0` |
| `--limit` | Limit the number of files downloaded per logic group (useful for testing/verification). | None |
| `--user-agent` | Custom User-Agent header to use for HTTP requests. | A modern Chrome User-Agent |

---

## Examples

### 1. Test Run (Verify setup with a limit of 2 files per logic group)
```bash
python3 download_benchmarks.py --year 2020 --dest ./benchmarks --limit 2
```

### 2. Full Download for SMT-COMP 2020
```bash
python3 download_benchmarks.py --year 2020 --dest ./benchmarks --delay 1.5
```

### 3. Full Download for SMT-COMP 2014 (using a Proxy)
```bash
python3 download_benchmarks.py --year 2014 --dest ./benchmarks --proxy http://10.10.1.10:3128
```

---

## Directory Structure

The downloaded benchmarks will be organized in the destination folder according to the standard SMT-LIB structure:

```text
<dest>/
└── non-incremental/
    ├── QF_LRA/
    │   └── <benchmark files...>
    └── QF_UF/
        └── <benchmark files...>
└── incremental/ (Only for 2020)
    └── QF_UF/
        └── <benchmark files...>
```
