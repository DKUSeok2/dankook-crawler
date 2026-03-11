# 📥 Web Crawling Attachment Downloader (Desktop Program Design)

## 1. Overview

This project describes a **desktop application that crawls websites and
automatically downloads attachments** such as PDF, ZIP, DOCX, PPTX, and
HWP files.

The user only needs to provide: - Start URL - File extensions to
download - Save directory

The program will then automatically: - Crawl pages - Visit posts -
Detect attachment links - Download files - Avoid duplicates - Show
progress

------------------------------------------------------------------------

# 2. System Architecture

Desktop Application │ ├─ UI (User Interface) │ ├ URL input │ ├ File type
selection │ ├ Save directory │ └ Start crawling button │ ├─ Web Crawler
│ ├ Collect post links │ ├ Handle pagination │ └ Navigate site │ ├─
Attachment Extractor │ ├ Detect attachment links │ └ Filter by file
extension │ └─ Download Manager ├ Download files ├ Retry failures ├
Remove duplicates └ Track progress

------------------------------------------------------------------------

# 3. Recommended Tech Stack

## Crawling

Playwright

Capabilities: - Works with JavaScript-heavy sites - Click buttons -
Navigate pages - Login automation

Alternatives: - Selenium - Puppeteer

------------------------------------------------------------------------

## HTML Parsing

BeautifulSoup

Capabilities: - Extract attachment links - Parse post lists

------------------------------------------------------------------------

## File Download

requests / aiohttp

Capabilities: - Streaming download - Parallel downloads

------------------------------------------------------------------------

## GUI

Recommended: - PySide6 - PyQt6

Advantages: - Native desktop interface - Python ecosystem compatibility

------------------------------------------------------------------------

## Packaging

PyInstaller

Output: - Windows: .exe - macOS: .app

------------------------------------------------------------------------

# 4. Example UI Layout

  ----------------------------------------
  Attachment Auto Downloader

  Start URL: https://example.com/board

  File Types: \[✓\] pdf \[✓\] zip \[✓\]
  docx \[✓\] hwp \[✓\] pptx

  Save Folder: /Downloads/files

  \[ Start Crawling \]
  ----------------------------------------

Progress

Posts scanned: 45 / 120 Attachments found: 67

Download Progress ███████████ 52%

Files report.pdf dataset.zip slides.pptx

------------------------------------------------------------------------

# 5. Crawling Workflow

1.  Open the start URL
2.  Collect post links
3.  Visit each post
4.  Extract attachment links
5.  Download files
6.  Move to next page
7.  Repeat

------------------------------------------------------------------------

# 6. Example Algorithm

``` python
posts = crawl_post_list(start_url)

for post in posts:
    attachments = extract_attachment_links(post)

    for file_url in attachments:
        download_file(file_url)
```

------------------------------------------------------------------------

# 7. Advanced Features

## Login Support

-   Username/password input
-   Session persistence
-   Cookie reuse

## File Type Filtering

Supported:

pdf\
zip\
docx\
pptx\
hwp\
xlsx\
csv

## Duplicate Detection

Methods: - Filename check - Hash-based duplicate removal

## Parallel Downloads

Advantages: - Faster download speed - Better large-scale crawling

Example:

Thread Pool\
Worker 1\
Worker 2\
Worker 3

------------------------------------------------------------------------

# 8. Possible Future Extensions

AI-assisted crawling:

LLM analyzes webpage structure to identify: - Post links - Attachment
buttons - Download elements

Example flow:

User input → Website URL\
↓\
AI identifies board structure\
↓\
Crawler navigates automatically\
↓\
Attachments downloaded

------------------------------------------------------------------------

# 9. Estimated Development Time

Basic CLI crawler: \~3--4 hours\
GUI version: \~1--2 days\
Full production version: \~3--5 days

------------------------------------------------------------------------

# 10. Summary

This program combines: - Web crawling - Attachment extraction -
Automated downloading

to create a **powerful desktop tool for collecting files from websites
automatically**.
