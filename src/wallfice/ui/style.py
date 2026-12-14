STYLE = """
QWidget#simpleHome{background:#f4f7f8}
QFrame#daily{background:white;border:1px solid #d5e0e5;border-radius:12px}
QFrame#daily QPushButton{background:white;border:1px solid #c5d5d9;border-radius:6px;padding:6px 12px}
QFrame#daily QPushButton:hover{background:#e8f4f1}
QFrame#daily QPushButton#dailyAction{background:#086f65;color:white;font-weight:600}
QFrame#daily QPushButton#dailyAction:hover{background:#07564d}
QFrame#daily QComboBox{background:#f0f7f6;color:#0f514e;border:1px solid #c9ded8;border-radius:5px;font-weight:600}
QWidget#simpleHome QPushButton{border-radius:6px}
QPushButton#recentEntry{background:white;border:1px solid #d5e0e5;padding:11px 12px;text-align:left;color:#1c3e55}
QPushButton#recentEntry:hover{border-color:#277969;background:#edf7f6}
QWidget#simpleHome QLineEdit{background:white;border:1px solid #b5c7d4;border-radius:7px;padding:8px 11px;}
QWidget#simpleHome QLineEdit:focus{border:2px solid #127869;padding:7px 10px;}
QPushButton#homeTile{font-size:16px;font-weight:600;background:white;color:#203b52;border:1px solid #becbd4;border-radius:6px;padding:8px 14px;text-align:left;}
QPushButton#homeTile[action="docx"]{background:#eaf2ff;color:#214e89;border-color:#94afcf;}
QPushButton#homeTile[action="xlsx"]{background:#e6f4ec;color:#235943;border-color:#91b5a2;}
QPushButton#homeTile[action="pptx"]{background:#f3eefb;color:#623b89;border-color:#bc9cd9;}
QPushButton#homeTile[action="pdf"]{background:#fdf0eb;color:#863e31;border-color:#cba79c;}
QPushButton#homeTile:hover,QPushButton#homeTile:focus{border:2px solid #28577d;background:#eef5fb;}

QMainWindow,QDialog,QWidget{font-family:"Segoe UI","DejaVu Sans";font-size:14px;color:#192838;}
QMainWindow,QDialog{background:#f7f7f3}
QFrame#brandBar{background:#ffffff;border:0;border-bottom:1px solid #d5dfe2}
QLabel#brandMeta{color:#526a76;font-size:12px}
QFrame#tools{background:#e8e9e5;border-bottom:1px solid #aeb8bb;}
QPushButton{background:#f8f8f4;border:1px solid #a8b2b5;border-radius:3px;padding:7px 12px;color:#1b2e40}
QPushButton:hover{background:#e8eff5;border-color:#7896ac} QPushButton:pressed{background:#dae4ee}
QPushButton:disabled{color:#8e999b;background:#efefeb;border-color:#cccfca}
QPushButton#primary{background:#183c66;color:white;border:1px solid #142e4f;font-weight:600;}
QPushButton#primary:hover{background:#25527c} QPushButton#primary:disabled{background:#879bae}
QWidget#morning{background:#f5f7f9} QLabel#sectionTitle{color:#193d57;font-size:18px;font-weight:700} QFrame#historyPanel{background:#e8f1f0;border:1px solid #c5d9d6;border-radius:7px} QFrame#officeCard{background:white;border:1px solid #c9d4db;border-left:3px solid #398277;border-radius:6px;padding:2px} QTabBar::tab{padding:9px 18px;} QWidget#nav{background:#e9ebe7;} QWidget#desk{background:#fafaf7;} QWidget#proof{background:#f0f1ed;}
QLabel#kicker{color:#516475;font-size:12px;font-weight:600;} QLabel#title{font-size:26px;font-weight:700;color:#152e4e}
QLabel#sub{font-size:14px;color:#4f626c} QLabel#paneTitle{font-size:17px;font-weight:700;}
QLabel#part{font-size:12px;color:#4d6270;} QLabel#note{color:#5d6e76;font-size:12px}
QPushButton#navButton{text-align:left;padding:8px 10px;background:transparent;border:0}
QPushButton#navButton:checked{background:#194671;color:#fff;font-weight:600;}
QPushButton#navButton:hover:!checked{background:#dce4e5}
QListWidget{background:transparent;border:0;outline:0;} QListWidget::item{padding:7px 2px} QListWidget::item:selected{background:#d1e0e9;color:#183852}
QSplitter::handle{background:#abb6b8;} QTableView{background:#fff;alternate-background-color:#fbfcf9;gridline-color:#d0d6d4;border:1px solid #a9b5b8;selection-background-color:#d7e5f1;selection-color:#10293e}
QTableView::item{padding:4px} QTableView::item:selected{border:2px solid #214f79}
QHeaderView::section,QTableCornerButton::section{background:#e6e9e5;color:#485b66;border:0;border-bottom:1px solid #b2bdbb;border-right:1px solid #bbc3c0;padding:4px;font-size:12px;}
QFrame#change{background:#fcf1d7;border:1px solid #e8d5a5;border-left:3px solid #dda63e;border-radius:2px}
QLabel#changeText{font-size:13px;font-weight:600}
QPushButton#link{background:transparent;border:0;color:#255581;text-decoration:underline;padding:4px 6px}
QLineEdit,QComboBox,QSpinBox,QDateEdit,QPlainTextEdit{background:white;border:1px solid #a5b2b7;border-radius:2px;padding:7px}
QTextBrowser{background:#fffffc;border:1px solid #b1bdbb;padding:9px;selection-background-color:#d7e7f2}
QFrame#status{border-top:1px solid #acb6b9;background:#e5e9e5} QLabel#statusText{font-size:12px;color:#425761}
QPushButton#tab{background:#fff;border-bottom:2px solid #2a537e;font-weight:600;padding:5px 13px}
"""
