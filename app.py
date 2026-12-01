import sys, os, re, shutil, json
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QFileDialog, QLineEdit, QCheckBox, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QProgressBar,
    QFrame, QGroupBox, QSpinBox
)

APP_NAME = "VERTEX CFW"
TEXT_EXTS = {".lua",".cfg",".ini",".json",".xml",".html",".htm",".js",".css",
             ".txt",".md",".sql",".yml",".yaml",".toml",".log",".properties"}
URL_RE = re.compile(r'https?://[^\s"\'<>]+', re.IGNORECASE)
INVITE_RE = re.compile(r'(?:https?://)?(?:www\.)?(?:discord\.gg|discord\.com/invite)/[A-Za-z0-9-]+', re.IGNORECASE)

STYLE = """
QWidget { background:#10091d; color:#f3eaff; font-family:'Segoe UI'; font-size:10pt; }
QFrame#panel, QGroupBox { background:#1b1230; border:1px solid #563b78; border-radius:13px; }
QGroupBox { margin-top:12px; padding:14px 10px 10px 10px; font-weight:600; }
QGroupBox::title { subcontrol-origin: margin; left:14px; padding:0 6px; color:#d6b5ff; }
QLabel#brand { color:#d2a8ff; font-size:22pt; font-weight:800; letter-spacing:2px; }
QLabel#muted { color:#b9a7ce; }
QPushButton { background:#35204f; border:1px solid #8a5ac1; border-radius:9px; padding:9px 15px; color:#fff; font-weight:600; }
QPushButton:hover { background:#4a2b6c; border-color:#c18aff; }
QPushButton:disabled { color:#766783; background:#21172e; border-color:#493858; }
QPushButton#primary { background:#8547c7; border:1px solid #c18aff; }
QPushButton#danger { background:#492039; border:1px solid #a64b78; }
QLineEdit, QSpinBox { background:#120c20; border:1px solid #624781; border-radius:8px; padding:8px; color:#fff; }
QTabWidget::pane { border:1px solid #563b78; border-radius:10px; background:#171026; }
QTabBar::tab { background:#211632; padding:10px 18px; border-top-left-radius:8px; border-top-right-radius:8px; color:#c9b7dd; }
QTabBar::tab:selected { background:#61358b; color:white; }
QTableWidget { background:#130d20; alternate-background-color:#1d1430; gridline-color:#38254d; border:0; }
QHeaderView::section { background:#2b1a40; color:#e8d8ff; padding:8px; border:0; }
QProgressBar { border:1px solid #563b78; border-radius:6px; background:#130d20; text-align:center; }
QProgressBar::chunk { background:#a56be0; border-radius:5px; }
QCheckBox { spacing:8px; }
"""

class Scanner(QThread):
    done = Signal(list, list)
    def __init__(self, files):
        super().__init__()
        self.files = files
    def run(self):
        found, errors = [], []
        for p in self.files:
            try:
                data = p.read_bytes()
                if b"\x00" in data[:4096]:
                    continue
                try: content = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    try: content = data.decode("cp1252")
                    except UnicodeDecodeError: continue
                for line_no, line in enumerate(content.splitlines(), 1):
                    for m in URL_RE.finditer(line):
                        url = m.group(0).rstrip(".,);]")
                        kind = "Discord" if INVITE_RE.search(url) else "Web"
                        found.append({"file":str(p), "line":line_no, "url":url, "kind":kind})
            except Exception as e:
                errors.append(f"{p}: {e}")
        self.done.emit(found, errors)

class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VERTEX CFW — FiveM File Cleaner")
        self.resize(1180, 760)
        self.files, self.results, self.errors = [], [], []
        root = QWidget(); self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(24,18,24,18); outer.setSpacing(13)

        top = QHBoxLayout()
        brandbox = QVBoxLayout()
        brand = QLabel("VERTEX CFW"); brand.setObjectName("brand")
        sub = QLabel("FIVEM FILE CLEANER  •  LINK SCANNER"); sub.setObjectName("muted")
        brandbox.addWidget(brand); brandbox.addWidget(sub)
        top.addLayout(brandbox); top.addStretch()
        self.lang = QLabel("PURPLE EDITION  |  WINDOWS"); self.lang.setObjectName("muted")
        top.addWidget(self.lang); outer.addLayout(top)

        heading = QHBoxLayout()
        title = QLabel("تنظيف ملفات FiveM"); title.setStyleSheet("font-size:24pt;font-weight:800;")
        desc = QLabel("أضف الملفات أو المجلدات، افحص الروابط، ثم اختر ما تريد إزالته.")
        desc.setObjectName("muted")
        heading.addWidget(title); heading.addStretch(); heading.addWidget(desc)
        outer.addLayout(heading)

        setup = QFrame(); setup.setObjectName("panel")
        grid = QGridLayout(setup); grid.setContentsMargins(16,14,16,14); grid.setHorizontalSpacing(12); grid.setVerticalSpacing(10)
        grid.addWidget(QLabel("1  •  اختيار الملفات والمجلدات"),0,0,1,2)
        self.path_label = QLabel("لم تتم إضافة ملفات بعد"); self.path_label.setObjectName("muted")
        self.path_label.setWordWrap(True)
        grid.addWidget(self.path_label,1,0,1,2)
        addfiles = QPushButton("＋ إضافة ملفات"); addfiles.clicked.connect(self.add_files)
        addfolder = QPushButton("▣ إضافة مجلد"); addfolder.clicked.connect(self.add_folder)
        grid.addWidget(addfiles,2,0); grid.addWidget(addfolder,2,1)
        grid.addWidget(QLabel("2  •  بدء الفحص"),0,2,1,2)
        self.scan_btn = QPushButton("بدء الفحص  (Ctrl + Enter)"); self.scan_btn.setObjectName("primary"); self.scan_btn.clicked.connect(self.scan)
        self.clear_btn = QPushButton("مسح الاختيار"); self.clear_btn.clicked.connect(self.clear_files)
        grid.addWidget(self.scan_btn,1,2,1,2); grid.addWidget(self.clear_btn,2,2)
        self.progress = QProgressBar(); self.progress.setValue(0); grid.addWidget(self.progress,3,0,1,4)
        outer.addWidget(setup)

        adv = QGroupBox("إعدادات متقدمة")
        ar = QHBoxLayout(adv)
        self.discord_cb = QCheckBox("روابط Discord"); self.discord_cb.setChecked(True)
        self.web_cb = QCheckBox("روابط المواقع"); self.web_cb.setChecked(True)
        self.backup_cb = QCheckBox("إنشاء نسخة احتياطية قبل الحذف"); self.backup_cb.setChecked(True)
        self.backup_cb.setStyleSheet("color:#d5aaff;font-weight:700")
        ar.addWidget(self.discord_cb); ar.addWidget(self.web_cb); ar.addStretch(); ar.addWidget(self.backup_cb)
        outer.addWidget(adv)

        result_panel = QFrame(); result_panel.setObjectName("panel")
        rp = QVBoxLayout(result_panel); rp.setContentsMargins(14,12,14,12)
        topres = QHBoxLayout()
        label = QLabel("3  •  مراجعة النتائج وتنظيفها"); label.setStyleSheet("font-size:14pt;font-weight:700;")
        self.count_label = QLabel("الروابط المكتشفة: 0   |   المحددة: 0"); self.count_label.setObjectName("muted")
        topres.addWidget(label); topres.addStretch(); topres.addWidget(self.count_label); rp.addLayout(topres)
        self.tabs = QTabWidget()
        self.table = QTableWidget(0,4); self.table.setHorizontalHeaderLabels(["تحديد","النوع","الرابط","الملف / السطر"])
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch)
        self.table.setColumnWidth(0,65); self.table.setColumnWidth(1,95); self.table.setAlternatingRowColors(True)
        self.tabs.addTab(self.table,"روابط المطابقة")
        self.stats = QLabel("ابدأ بإضافة ملفات أو مجلد ثم اضغط بدء الفحص."); self.stats.setAlignment(Qt.AlignCenter)
        self.tabs.addTab(self.stats,"الإحصائيات والسجل")
        rp.addWidget(self.tabs,1)
        bottom = QHBoxLayout()
        self.delete_btn = QPushButton("حذف الروابط المحددة"); self.delete_btn.setObjectName("danger"); self.delete_btn.clicked.connect(self.remove_selected); self.delete_btn.setEnabled(False)
        self.select_btn = QPushButton("تحديد الكل"); self.select_btn.clicked.connect(self.select_all)
        self.restore_btn = QPushButton("فتح مجلد النسخ الاحتياطية"); self.restore_btn.clicked.connect(self.open_backups)
        bottom.addWidget(self.delete_btn); bottom.addWidget(self.select_btn); bottom.addStretch(); bottom.addWidget(self.restore_btn)
        rp.addLayout(bottom); outer.addWidget(result_panel,1)
        self.setStyleSheet(STYLE)

    def add_files(self):
        names,_ = QFileDialog.getOpenFileNames(self,"اختر ملفات FiveM","","All files (*.*)")
        self._add([Path(x) for x in names])
    def add_folder(self):
        name = QFileDialog.getExistingDirectory(self,"اختر مجلد السيرفر")
        if name:
            paths = [p for p in Path(name).rglob("*") if p.is_file() and p.suffix.lower() in TEXT_EXTS]
            self._add(paths)
    def _add(self, paths):
        for p in paths:
            if p.is_file() and p not in self.files and (p.suffix.lower() in TEXT_EXTS or p.suffix == ""):
                self.files.append(p)
        self.path_label.setText(f"تم اختيار {len(self.files)} ملف نصي قابل للفحص")
    def clear_files(self):
        self.files=[]; self.results=[]; self.table.setRowCount(0)
        self.path_label.setText("لم تتم إضافة ملفات بعد"); self.update_count()
    def scan(self):
        if not self.files:
            QMessageBox.information(self,"VERTEX CFW","أضف ملفات أو مجلداً أولاً."); return
        self.scan_btn.setEnabled(False); self.progress.setRange(0,0)
        self.scanner=Scanner(self.files); self.scanner.done.connect(self.scan_done); self.scanner.start()
    def scan_done(self, found, errors):
        self.progress.setRange(0,100); self.progress.setValue(100); self.scan_btn.setEnabled(True)
        self.errors=errors
        self.results=[r for r in found if (r["kind"]=="Discord" and self.discord_cb.isChecked()) or (r["kind"]=="Web" and self.web_cb.isChecked())]
        self.table.setRowCount(0)
        for r in self.results:
            row=self.table.rowCount(); self.table.insertRow(row)
            check=QTableWidgetItem(); check.setFlags(Qt.ItemIsEnabled|Qt.ItemIsUserCheckable); check.setCheckState(Qt.Unchecked)
            self.table.setItem(row,0,check)
            self.table.setItem(row,1,QTableWidgetItem(r["kind"]))
            self.table.setItem(row,2,QTableWidgetItem(r["url"]))
            self.table.setItem(row,3,QTableWidgetItem(f'{Path(r["file"]).name} : {r["line"]}'))
        self.stats.setText(f"اكتمل الفحص\nالملفات المفحوصة: {len(self.files)}\nالروابط المكتشفة: {len(self.results)}\nأخطاء القراءة: {len(errors)}")
        self.tabs.setCurrentIndex(0); self.delete_btn.setEnabled(bool(self.results)); self.update_count()
    def update_count(self):
        selected=sum(1 for i in range(self.table.rowCount()) if self.table.item(i,0).checkState()==Qt.Checked)
        self.count_label.setText(f"الروابط المكتشفة: {len(self.results)}   |   المحددة: {selected}")
    def select_all(self):
        for i in range(self.table.rowCount()):
            self.table.item(i,0).setCheckState(Qt.Checked)
        self.update_count()
    def remove_selected(self):
        chosen=[]
        for i,r in enumerate(self.results):
            if self.table.item(i,0).checkState()==Qt.Checked:
                chosen.append(r["url"])
        chosen=list(dict.fromkeys(chosen))
        if not chosen:
            QMessageBox.information(self,"VERTEX CFW","حدد رابطاً واحداً على الأقل."); return
        ans=QMessageBox.question(self,"تأكيد الحذف",f"سيتم حذف {len(chosen)} رابطاً من الملفات المفحوصة. هل تريد المتابعة؟",QMessageBox.Yes|QMessageBox.No)
        if ans != QMessageBox.Yes: return
        backup_root=Path.home()/"VERTEX_CFW_Backups"/datetime.now().strftime("%Y%m%d_%H%M%S")
        changed=0; failed=[]
        by_file={}
        for r in self.results:
            if r["url"] in chosen: by_file.setdefault(Path(r["file"]),set()).add(r["url"])
        for path, urls in by_file.items():
            try:
                raw=path.read_bytes()
                try: text=raw.decode("utf-8-sig"); enc="utf-8-sig"
                except UnicodeDecodeError: text=raw.decode("cp1252"); enc="cp1252"
                new=text
                for u in urls: new=new.replace(u,"")
                if new != text:
                    if self.backup_cb.isChecked():
                        dest=backup_root/path.name
                        dest.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copy2(path,dest)
                    path.write_text(new,encoding=enc)
                    changed+=1
            except Exception as e: failed.append(f"{path}: {e}")
        QMessageBox.information(self,"VERTEX CFW",f"تم تعديل {changed} ملف.\n"+("تم إنشاء نسخة احتياطية في مجلد VERTEX_CFW_Backups داخل مجلد المستخدم." if self.backup_cb.isChecked() else "لم يتم إنشاء نسخة احتياطية.")+ (f"\nتعذر تعديل {len(failed)} ملف." if failed else ""))
        self.scan()
    def open_backups(self):
        p=Path.home()/"VERTEX_CFW_Backups"; p.mkdir(exist_ok=True)
        os.startfile(str(p)) if sys.platform=="win32" else QMessageBox.information(self,"Backups",str(p))

if __name__ == "__main__":
    app=QApplication(sys.argv); app.setFont(QFont("Segoe UI",10))
    w=Main(); w.show(); sys.exit(app.exec())
