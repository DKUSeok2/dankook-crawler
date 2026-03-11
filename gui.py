import sys
import os
import threading

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QCheckBox, QProgressBar, QTextEdit,
    QFileDialog, QGroupBox,
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont

from crawler import DankookCrawler


# ──────────────────────────────────────────────────────────
# 백그라운드 워커
# ──────────────────────────────────────────────────────────

class CrawlerWorker(QThread):
    progress = Signal(str, str, int)   # kind, message, count
    finished = Signal(list, list)      # downloaded_files, failed_files

    def __init__(self, board_url: str, save_dir: str, file_types: list[str]):
        super().__init__()
        self.board_url = board_url
        self.save_dir = save_dir
        self.file_types = file_types
        self.stop_event = threading.Event()

    def run(self):
        crawler = DankookCrawler(
            board_url=self.board_url,
            save_dir=self.save_dir,
            file_types=self.file_types,
            progress_callback=lambda kind, msg, cnt: self.progress.emit(kind, msg, cnt),
            stop_event=self.stop_event,
        )
        downloaded, failed = crawler.run_sync()
        self.finished.emit(downloaded, failed)

    def stop(self):
        self.stop_event.set()


# ──────────────────────────────────────────────────────────
# 메인 윈도우
# ──────────────────────────────────────────────────────────

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker: CrawlerWorker | None = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle('단국대 첨부파일 다운로더')
        self.setMinimumSize(720, 640)
        self.resize(760, 700)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 20, 24, 20)

        # ── 타이틀 ──
        title = QLabel('단국대 학과공지 첨부파일 다운로더')
        f = QFont()
        f.setPointSize(16)
        f.setBold(True)
        title.setFont(f)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        # ── URL 입력 ──
        url_box = QGroupBox('게시판 URL')
        url_inner = QVBoxLayout(url_box)
        hint = QLabel('예) https://cms.dankook.ac.kr/web/sw/-1')
        hint.setStyleSheet('color: #888; font-size: 11px;')
        url_inner.addWidget(hint)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText('학과 공지사항 URL 입력...')
        self.url_input.setMinimumHeight(36)
        url_inner.addWidget(self.url_input)
        layout.addWidget(url_box)

        # ── 파일 형식 ──
        type_box = QGroupBox('다운로드할 파일 형식')
        type_inner = QHBoxLayout(type_box)
        self.type_checks: dict[str, QCheckBox] = {}
        for label, ext in [('PDF', 'pdf'), ('HWP', 'hwp'), ('DOCX', 'docx'),
                            ('PPTX', 'pptx'), ('XLSX', 'xlsx'), ('ZIP', 'zip')]:
            cb = QCheckBox(label)
            cb.setChecked(True)
            type_inner.addWidget(cb)
            self.type_checks[ext] = cb
        type_inner.addStretch()
        layout.addWidget(type_box)

        # ── 저장 폴더 ──
        folder_box = QGroupBox('저장 폴더')
        folder_inner = QHBoxLayout(folder_box)
        self.folder_input = QLineEdit()
        default = os.path.join(os.path.expanduser('~'), 'Downloads', 'dankook_notices')
        self.folder_input.setText(default)
        browse_btn = QPushButton('찾아보기')
        browse_btn.setFixedWidth(80)
        browse_btn.clicked.connect(self._browse_folder)
        folder_inner.addWidget(self.folder_input)
        folder_inner.addWidget(browse_btn)
        layout.addWidget(folder_box)

        # ── 버튼 ──
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton('다운로드 시작')
        self.start_btn.setMinimumHeight(44)
        self.start_btn.setStyleSheet(self._btn_style('#2196F3', '#1976D2'))
        self.start_btn.clicked.connect(self._start)

        self.stop_btn = QPushButton('중지')
        self.stop_btn.setMinimumHeight(44)
        self.stop_btn.setFixedWidth(100)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet(self._btn_style('#F44336', '#D32F2F'))
        self.stop_btn.clicked.connect(self._stop)

        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.stop_btn)
        layout.addLayout(btn_row)

        # ── 진행 상황 ──
        prog_box = QGroupBox('진행 상황')
        prog_inner = QVBoxLayout(prog_box)

        self.status_label = QLabel('대기 중...')
        self.status_label.setWordWrap(True)
        prog_inner.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        prog_inner.addWidget(self.progress_bar)

        prog_inner.addWidget(QLabel('다운로드된 파일:'))
        self.files_text = QTextEdit()
        self.files_text.setReadOnly(True)
        self.files_text.setMaximumHeight(160)
        self.files_text.setStyleSheet('background: #F5F5F5; font-size: 12px;')
        prog_inner.addWidget(self.files_text)

        self.count_label = QLabel('다운로드: 0개')
        cf = QFont()
        cf.setBold(True)
        self.count_label.setFont(cf)
        prog_inner.addWidget(self.count_label)

        layout.addWidget(prog_box)

    # ── 헬퍼 ──

    @staticmethod
    def _btn_style(color: str, hover: str) -> str:
        return (
            f'QPushButton {{'
            f'  background-color: {color}; color: white;'
            f'  border: none; border-radius: 6px;'
            f'  font-size: 14px; font-weight: bold; }}'
            f'QPushButton:hover {{ background-color: {hover}; }}'
            f'QPushButton:disabled {{ background-color: #BDBDBD; }}'
        )

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, '저장 폴더 선택', self.folder_input.text()
        )
        if folder:
            self.folder_input.setText(folder)

    def _selected_types(self) -> list[str]:
        return [ext for ext, cb in self.type_checks.items() if cb.isChecked()]

    # ── 동작 ──

    def _start(self):
        url = self.url_input.text().strip()
        save_dir = self.folder_input.text().strip()

        if not url or not url.startswith('http'):
            self._set_status('올바른 URL을 입력해주세요. (https://... 형식)', 'red')
            return
        if not save_dir:
            self._set_status('저장 폴더를 선택해주세요.', 'red')
            return
        if not self._selected_types():
            self._set_status('파일 형식을 하나 이상 선택해주세요.', 'red')
            return

        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.files_text.clear()
        self.count_label.setText('다운로드: 0개')
        self._last_post_title = ''
        self._set_status('크롤링 시작...', '')

        self.worker = CrawlerWorker(url, save_dir, self._selected_types())
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.start()

    def _stop(self):
        if self.worker:
            self.worker.stop()
            self._set_status('중지 요청 중...', 'orange')

    def _on_progress(self, kind: str, message: str, count: int):
        self.status_label.setText(message)

        if kind in ('download', 'content'):
            if '\t' in message:
                post_title, filename = message.split('\t', 1)
                if post_title != self._last_post_title:
                    self._last_post_title = post_title
                    self.files_text.append(f'\n📌 {post_title}')
                icon = '📄' if kind == 'content' else '✓ '
                self.files_text.append(f'    {icon}  {filename}')
            else:
                self.files_text.append(f'✓  {message}')

            if kind == 'download':
                self.count_label.setText(f'다운로드: {count}개')

        elif kind == 'error':
            self.files_text.append(f'✗  {message}')

    def _on_finished(self, downloaded: list, failed: list):
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)

        msg = f'완료!  {len(downloaded)}개 파일 다운로드'
        if failed:
            msg += f',  {len(failed)}개 실패'
        color = 'green' if not failed else 'darkorange'
        self._set_status(msg, color)
        self.count_label.setText(f'다운로드: {len(downloaded)}개')

    def _set_status(self, text: str, color: str):
        style = f'color: {color}; font-weight: bold;' if color else ''
        self.status_label.setStyleSheet(style)
        self.status_label.setText(text)


# ──────────────────────────────────────────────────────────

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
