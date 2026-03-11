"""
단국대학교 학과공지 첨부파일 크롤러

핵심 발견사항:
- 게시글 제목 링크: href="#none", onclick="_dku_bbs_web_BbsPortlet_viewMessage(msgId, ...)"
- 게시글 상세 URL: /web/{site}/-1?...&_{portlet}_bbsMessageId={msgId}
- 첨부파일 URL: /documents/portlet_file_entry/... (로그인 불필요)
- 페이지네이션: BbsPortlet URL의 _cur 파라미터
- Playwright 불필요 — requests + BeautifulSoup 으로 충분
"""

import re
import os
import hashlib
import time
import threading

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, unquote, parse_qs, urlencode, urlunparse


class DankookCrawler:
    def __init__(self, board_url: str, save_dir: str, file_types=None,
                 progress_callback=None, stop_event=None):
        self.board_url = board_url.split('#')[0]
        self.save_dir = save_dir
        self.file_types = [t.lower() for t in (file_types or ['pdf', 'hwp', 'docx', 'pptx', 'xlsx', 'zip'])]
        self.progress_callback = progress_callback
        self.stop_event = stop_event or threading.Event()

        self.downloaded_hashes: set[str] = set()
        self.downloaded_files: list[str] = []
        self.failed_files: list[dict] = []

        parsed = urlparse(self.board_url)
        self.base_url = f"{parsed.scheme}://{parsed.netloc}"

        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': (
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/120.0.0.0 Safari/537.36'
            ),
            'Referer': self.base_url,
        })

    # ──────────────────────────────────────────────
    # 유틸
    # ──────────────────────────────────────────────

    def _report(self, kind: str, message: str, count: int = 0):
        if self.progress_callback:
            self.progress_callback(kind, message, count)

    def _should_stop(self) -> bool:
        return self.stop_event.is_set()

    def _fetch(self, url: str) -> BeautifulSoup | None:
        try:
            resp = self.session.get(url, timeout=60)
            resp.raise_for_status()
            return BeautifulSoup(resp.text, 'html.parser')
        except Exception as e:
            self._report('error', f'페이지 로드 실패: {url} ({e})', 0)
            return None

    # ──────────────────────────────────────────────
    # 진입점
    # ──────────────────────────────────────────────

    def run_sync(self) -> tuple[list, list]:
        os.makedirs(self.save_dir, exist_ok=True)

        try:
            self._crawl_all_pages()
        except Exception as e:
            self._report('error', f'크롤링 중 오류: {e}', 0)

        msg = f'완료!  {len(self.downloaded_files)}개 파일 다운로드'
        if self.failed_files:
            msg += f',  {len(self.failed_files)}개 실패'
        self._report('done', msg, len(self.downloaded_files))
        return self.downloaded_files, self.failed_files

    # ──────────────────────────────────────────────
    # 페이지 순회
    # ──────────────────────────────────────────────

    def _crawl_all_pages(self):
        current_url = self.board_url
        page_num = 1
        visited: set[str] = set()

        while current_url and not self._should_stop():
            if current_url in visited:
                break
            visited.add(current_url)

            self._report('page', f'페이지 {page_num} 수집 중...', page_num)
            soup = self._fetch(current_url)
            if soup is None:
                break

            # 게시글 URL 목록 추출
            post_urls = self._extract_post_urls(soup, current_url)
            if not post_urls:
                self._report('info', '게시글을 찾을 수 없습니다. URL을 확인해주세요.', 0)
                break

            self._report('info', f'{len(post_urls)}개 게시글 발견', len(post_urls))

            for i, (title, post_url) in enumerate(post_urls):
                if self._should_stop():
                    break
                self._report('post', f'게시글 {i + 1}/{len(post_urls)}: {title[:30]}', i + 1)
                self._process_post(post_url, title)
                time.sleep(0.3)

            # 다음 페이지
            next_url = self._get_next_page_url(soup, current_url)
            if next_url and next_url not in visited:
                current_url = next_url
                page_num += 1
            else:
                break

    # ──────────────────────────────────────────────
    # 게시글 URL 추출
    # ──────────────────────────────────────────────

    def _extract_post_urls(self, soup: BeautifulSoup, board_url: str) -> list[tuple[str, str]]:
        """
        onclick="_dku_bbs_web_BbsPortlet_viewMessage(msgId, ...)" 패턴에서
        게시글 URL을 구성합니다.
        """
        results: list[tuple[str, str]] = []
        seen: set[str] = set()

        parsed = urlparse(board_url)
        qs = parse_qs(parsed.query)

        # portlet ID 추출 (URL에 있으면 사용, 없으면 HTML에서 추출)
        portlet_id = ''
        for key in qs:
            if key == 'p_p_id':
                portlet_id = qs[key][0]
                break

        if not portlet_id:
            # onclick에서 portlet ID 패턴 추출
            # onclick="_dku_bbs_web_BbsPortlet_viewMessage(...)" 에서
            # 선행 _ 를 제외하고 portlet ID 만 추출
            for a in soup.find_all('a', onclick=True):
                m = re.search(r'_([a-zA-Z][\w]*BbsPortlet)_viewMessage', a['onclick'])
                if m:
                    portlet_id = m.group(1)
                    break

        if not portlet_id:
            portlet_id = 'dku_bbs_web_BbsPortlet'  # 기본값

        # 현재 페이지 번호 (cur 파라미터)
        cur = qs.get(f'_{portlet_id}_cur', ['1'])[0]
        order_by = qs.get(f'_{portlet_id}_orderBy', ['createDate'])[0]

        # base_path: board URL의 path 부분 (쿼리 제거)
        base_path_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, '', '', ''))

        for a in soup.find_all('a', onclick=True):
            onclick = a.get('onclick', '')
            m = re.search(r'_viewMessage\((\d+)', onclick)
            if not m:
                continue
            msg_id = m.group(1)
            if msg_id in seen:
                continue
            seen.add(msg_id)

            post_url = (
                f"{base_path_url}"
                f"?p_p_id={portlet_id}"
                f"&p_p_lifecycle=0&p_p_state=normal&p_p_mode=view"
                f"&_{portlet_id}_cur={cur}"
                f"&_{portlet_id}_action=view_message"
                f"&_{portlet_id}_orderBy={order_by}"
                f"&_{portlet_id}_bbsMessageId={msg_id}"
            )
            title = a.get('title', '') or a.get_text(strip=True)
            results.append((title, post_url))

        return results

    # ──────────────────────────────────────────────
    # 게시글 처리
    # ──────────────────────────────────────────────

    def _process_post(self, post_url: str, post_title: str = ''):
        soup = self._fetch(post_url)
        if soup is None:
            return

        # 게시글 제목으로 서브폴더 생성
        safe_title = re.sub(r'[\\/:*?"<>|]', '_', post_title.strip()) or 'untitled'
        safe_title = safe_title[:80]
        post_dir = os.path.join(self.save_dir, safe_title)
        os.makedirs(post_dir, exist_ok=True)

        # 게시글 본문 텍스트 저장
        body = self._extract_body(soup)
        if body:
            saved = self._save_text(post_title, post_url, body, post_dir)
            if saved:
                self._report('content', f'{post_title}\t{saved}', len(self.downloaded_files))

        # 첨부파일 다운로드
        attachments = self._extract_attachments(soup, post_url)
        for att in attachments:
            if self._should_stop():
                break
            if self._download_file(att['url'], att['filename'], post_dir):
                self._report('download', f'{post_title}\t{att["filename"]}', len(self.downloaded_files))

    # ──────────────────────────────────────────────
    # 게시글 본문 추출 및 저장
    # ──────────────────────────────────────────────

    def _extract_body(self, soup: BeautifulSoup) -> str:
        """게시글 본문 텍스트 추출"""
        # 본문 영역
        body_el = soup.select_one('.content-wrap')
        if not body_el:
            return ''

        # 불필요한 태그 제거 (공유/인쇄 버튼 등)
        for tag in body_el.select('button, .share-wrap, .print-wrap, script, style'):
            tag.decompose()

        # 날짜 메타 추출
        date_td = ''
        author_td = ''
        portlet = soup.select_one('.portlet-boundary_dku_bbs_web_BbsPortlet_')
        if portlet:
            rows = portlet.find_all('tr')
            for row in rows:
                th_text = ' '.join(th.get_text(strip=True) for th in row.find_all('th'))
                td_els = row.find_all('td')
                if '날짜' in th_text and td_els:
                    date_td = td_els[0].get_text(strip=True).split('\n')[0].strip()
                if '작성자' in th_text and td_els:
                    author_td = td_els[0].get_text(strip=True)

        lines = []
        if date_td:
            lines.append(f'날짜: {date_td}')
        if author_td:
            lines.append(f'작성자: {author_td}')
        if lines:
            lines.append('')

        # 본문 텍스트 (빈 줄 정리)
        raw = body_el.get_text(separator='\n')
        for line in raw.splitlines():
            stripped = line.strip()
            lines.append(stripped)

        # 연속 빈 줄 제거
        result: list[str] = []
        prev_blank = False
        for line in lines:
            if line == '':
                if not prev_blank:
                    result.append('')
                prev_blank = True
            else:
                result.append(line)
                prev_blank = False

        return '\n'.join(result).strip()

    def _save_text(self, post_title: str, post_url: str, body: str,
                   save_dir: str | None = None) -> str | None:
        """본문을 내용.txt 로 저장, 파일명 반환"""
        target_dir = save_dir or self.save_dir
        filepath = os.path.join(target_dir, '내용.txt')

        content = f'[제목]\n{post_title}\n\n[URL]\n{post_url}\n\n[본문]\n{body}\n'
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            return '내용.txt'
        except Exception as e:
            self._report('error', f'텍스트 저장 실패: {e}', 0)
            return None

    # ──────────────────────────────────────────────
    # 첨부파일 추출
    # ──────────────────────────────────────────────

    def _extract_attachments(self, soup: BeautifulSoup, base_url: str) -> list[dict]:
        results: list[dict] = []
        seen: set[str] = set()

        for a in soup.find_all('a', href=True):
            href = a.get('href', '')
            if not href or href in ('#', '#none'):
                continue

            full_url = urljoin(base_url, href)
            is_liferay = 'portlet_file_entry' in href or (
                '/documents/' in href and self.base_url in full_url
            )
            ext = self._get_ext(href)
            is_direct = ext in self.file_types

            if (is_liferay or is_direct) and full_url not in seen:
                seen.add(full_url)
                if is_liferay and 'download=true' not in full_url:
                    sep = '&' if '?' in full_url else '?'
                    full_url += f'{sep}download=true'
                filename = self._extract_filename(href, a.get_text(strip=True))
                results.append({'url': full_url, 'filename': filename})

        return results

    # ──────────────────────────────────────────────
    # 페이지네이션
    # ──────────────────────────────────────────────

    def _get_next_page_url(self, soup: BeautifulSoup, current_url: str) -> str | None:
        # title 속성 또는 텍스트로 "다음페이지" 링크 탐색
        for a in soup.find_all('a', href=True):
            title_attr = a.get('title', '')
            text = a.get_text(strip=True)
            if title_attr in ('다음페이지', '다음', 'Next') or \
               text in ('다음페이지', '다음', 'Next', '>', '›', '▶'):
                href = a.get('href', '')
                if href and href not in ('#', '#none', ''):
                    return urljoin(current_url, href)
        return None

    # ──────────────────────────────────────────────
    # 파일 다운로드
    # ──────────────────────────────────────────────

    def _download_file(self, url: str, filename: str,
                       save_dir: str | None = None) -> bool:
        try:
            resp = self.session.get(url, stream=True, timeout=60)
            if resp.status_code != 200:
                self.failed_files.append({'filename': filename, 'reason': f'HTTP {resp.status_code}'})
                return False

            content = resp.content

            # 중복 제거 (MD5)
            h = hashlib.md5(content).hexdigest()
            if h in self.downloaded_hashes:
                return False
            self.downloaded_hashes.add(h)

            # Content-Disposition에서 실제 파일명 추출
            cd = resp.headers.get('Content-Disposition', '')
            if 'filename' in cd.lower():
                m = re.search(r"filename\*?=(?:UTF-8'')?([^;\n]+)", cd, re.IGNORECASE)
                if m:
                    fn = unquote(m.group(1).strip().strip('"\''))
                    if fn:
                        filename = re.sub(r'[\\/:*?"<>|]', '_', fn)

            target_dir = save_dir or self.save_dir
            filepath = os.path.join(target_dir, filename)
            if os.path.exists(filepath):
                base, ext = os.path.splitext(filename)
                i = 1
                while os.path.exists(filepath):
                    filepath = os.path.join(target_dir, f'{base}_{i}{ext}')
                    i += 1

            with open(filepath, 'wb') as f:
                f.write(content)

            self.downloaded_files.append(os.path.basename(filepath))
            return True

        except Exception as e:
            self.failed_files.append({'filename': filename, 'reason': str(e)})
            return False

    # ──────────────────────────────────────────────
    # 헬퍼
    # ──────────────────────────────────────────────

    def _get_ext(self, url: str) -> str:
        decoded = unquote(urlparse(url).path)
        m = re.search(r'\.([a-zA-Z0-9]{2,5})(?:/[^/]*)?$', decoded)
        return m.group(1).lower() if m else ''

    def _extract_filename(self, url: str, link_text: str) -> str:
        parts = unquote(urlparse(url).path).split('/')
        for part in reversed(parts):
            if re.search(r'\.[a-zA-Z0-9]{2,5}$', part):
                return re.sub(r'[\\/:*?"<>|]', '_', part)
        if link_text:
            clean = re.sub(r'[\\/:*?"<>|]', '_', link_text.strip())
            if clean:
                return clean
        return f'attachment_{int(time.time())}'
