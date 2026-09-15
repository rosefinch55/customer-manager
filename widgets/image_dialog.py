# -*- coding: utf-8 -*-
"""ImageDialog：货品图片管理弹窗（左侧缩略图列表 + 右侧大图预览 + 压缩统计）。

参照 widgets/dialogs.py 的 TableDialog 与 widgets/side_panel.py 的写法，
样式复用 theme.DIALOG_STYLE。图片的实际压缩/落盘在 image_store 里完成，
本文件只负责交互与展示，并即时把文件名列表写回数据库。
"""
import os

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QLabel,
    QPushButton, QFileDialog, QMessageBox, QScrollArea, QWidget
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPixmap, QIcon

import database as db
import image_store
from theme import DIALOG_STYLE
from utils import show_error


def format_size(num_bytes):
    """把字节数格式化成人话，用于直观展示「原图 4.2MB → 已压缩 268KB」。"""
    if num_bytes >= 1024 * 1024:
        return f'{num_bytes / 1024 / 1024:.1f}MB'
    if num_bytes >= 1024:
        return f'{num_bytes / 1024:.0f}KB'
    return f'{int(num_bytes)}B'


class ZoomImageDialog(QDialog):
    """查看大图：滚轮缩放（需按住 Ctrl），双击复位。"""

    def __init__(self, image_path, parent=None, style=None):
        super().__init__(parent)
        self.setWindowTitle('查看大图（Ctrl+滚轮缩放，双击复位）')
        self.resize(900, 700)
        # style 为可选参数：默认 None 时行为与重构前完全一致（保证经典版不受影响），
        # 新界面传入自己的主题，复用同一个组件而不复制副本。
        self.setStyleSheet(style or DIALOG_STYLE)

        self._base = QPixmap(image_path)
        self._scale = 1.0

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(False)
        scroll.setWidget(self.label)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(scroll, 1)
        self._apply()

    def _apply(self):
        if self._base.isNull():
            self.label.setText('图片无法读取')
            self.label.resize(200, 60)
            return
        w = max(1, int(round(self._base.width() * self._scale)))
        h = max(1, int(round(self._base.height() * self._scale)))
        self.label.setPixmap(self._base.scaled(
            w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.label.resize(w, h)

    def wheelEvent(self, event):
        # 只有按住 Ctrl 才缩放，否则交给滚动条正常翻看
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.25 if event.angleDelta().y() > 0 else 0.8
            self._scale = max(0.1, min(self._scale * factor, 8.0))
            self._apply()
            event.accept()
        else:
            super().wheelEvent(event)

    def mouseDoubleClickEvent(self, event):
        self._scale = 1.0
        self._apply()
        event.accept()


class ImageDialog(QDialog):
    """图片管理弹窗：增删图片、设为主图、双击看大图。"""

    THUMB_ICON = QSize(96, 96)

    def __init__(self, product_code, product_name, images_str, parent=None, style=None):
        super().__init__(parent)
        self.product_code = str(product_code)
        # 逗号分隔的文件名列表，第一个是主图
        self.images = [n.strip() for n in str(images_str or '').split(',') if n.strip()]

        self.setWindowTitle(f'图片管理 - {self.product_code} {product_name}')
        self.setMinimumSize(860, 580)
        # style 可选：默认 None 时用经典版样式（旧界面行为不变），新界面传入 v2 主题
        self._style = style
        self.setStyleSheet(style or DIALOG_STYLE)

        self._build_ui()
        self._reload_list()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel(f'🖼️ 图片管理　编号 {self.product_code}')
        title.setObjectName('dialogTitle')
        layout.addWidget(title)

        body = QHBoxLayout()
        body.setSpacing(16)

        self.list = QListWidget()
        self.list.setIconSize(self.THUMB_ICON)
        self.list.setFixedWidth(300)
        self.list.currentItemChanged.connect(self._on_current_changed)
        self.list.itemDoubleClicked.connect(lambda *_: self._open_zoom())
        body.addWidget(self.list)

        self.preview = QLabel('（无图片）')
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(400, 400)
        self.preview.setStyleSheet('background: #f7f7f5; border: 1px solid #e6e6e6; border-radius: 8px; color: #787671;')
        body.addWidget(self.preview, 1)

        layout.addLayout(body, 1)

        btns = QHBoxLayout()
        btns.setSpacing(8)

        btn_add = QPushButton('➕ 添加图片')
        btn_add.setProperty('class', 'btn_success')
        btn_add.clicked.connect(self.add_images)

        btn_del = QPushButton('🗑️ 删除选中')
        btn_del.setProperty('class', 'btn_danger')
        btn_del.clicked.connect(self.delete_selected)

        btn_main = QPushButton('⭐ 设为主图')
        btn_main.setProperty('class', 'btn_warning')
        btn_main.clicked.connect(self.set_as_main)

        btn_zoom = QPushButton('🔍 查看大图')
        btn_zoom.setProperty('class', 'btn_outline')
        btn_zoom.clicked.connect(self._open_zoom)

        btns.addWidget(btn_add)
        btns.addWidget(btn_del)
        btns.addWidget(btn_main)
        btns.addWidget(btn_zoom)
        btns.addStretch()
        layout.addLayout(btns)

        self.status_label = QLabel('选择「添加图片」可一次选多张，程序自动压缩后入库。')
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet('font-size: 12px; color: #787671;')
        layout.addWidget(self.status_label)

        close_row = QHBoxLayout()
        close_row.addStretch()
        btn_close = QPushButton('关闭')
        btn_close.setProperty('class', 'btn_primary')
        btn_close.setFixedWidth(100)
        btn_close.clicked.connect(self.accept)
        close_row.addWidget(btn_close)
        layout.addLayout(close_row)

    # ------------------------------------------------------------------
    # 列表与预览
    # ------------------------------------------------------------------
    def _reload_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        for i, name in enumerate(self.images):
            text = f'★ {name}' if i == 0 else name
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            try:
                pm = QPixmap(image_store.thumb_path(self.product_code, name))
                if not pm.isNull():
                    item.setIcon(QIcon(pm.scaled(
                        self.THUMB_ICON,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)))
            except Exception:
                # 缩略图读不出来（文件被手工删了等）也不能让弹窗崩，静默降级为纯文字
                pass
            self.list.addItem(item)
        self.list.blockSignals(False)
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self._show_preview(None)

    def _current_name(self):
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_current_changed(self, *_):
        self._show_preview(self._current_name())

    def _show_preview(self, name):
        if not name:
            self.preview.setPixmap(QPixmap())
            self.preview.setText('（无图片）')
            return
        try:
            pm = QPixmap(image_store.main_image_path(self.product_code, name))
            if pm.isNull():
                self.preview.setPixmap(QPixmap())
                self.preview.setText('图片无法读取')
                return
            self.preview.setPixmap(pm.scaled(
                self.preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        except Exception:
            self.preview.setPixmap(QPixmap())
            self.preview.setText('图片无法读取')

    # ------------------------------------------------------------------
    # 操作
    # ------------------------------------------------------------------
    def add_images(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, '选择图片', '', '图片文件 (*.jpg *.jpeg *.png *.bmp *.webp *.gif)')
        if not files:
            return
        msgs = []
        for path in files:
            try:
                name, main_b, thumb_b, orig_b = image_store.add_image(self.product_code, path)
            except Exception as e:
                show_error(self, '图片处理失败', e)
                continue
            self.images.append(name)
            msgs.append(f'{os.path.basename(path)}：原图 {format_size(orig_b)} → '
                        f'已压缩 {format_size(main_b)}（缩略图 {format_size(thumb_b)}）')
        if msgs:
            self._persist()
            self._reload_list()
            self.status_label.setText('；'.join(msgs))

    def delete_selected(self):
        name = self._current_name()
        if not name:
            QMessageBox.warning(self, '提示', '请先在左侧选择一张图片')
            return
        reply = QMessageBox.question(
            self, '确认删除', f'确定删除图片 {name} 吗？（磁盘文件一并删除，不可恢复）',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        image_store.delete_image(self.product_code, name)
        if name in self.images:
            self.images.remove(name)
        self._persist()
        self._reload_list()
        self.status_label.setText(f'已删除 {name}')

    def set_as_main(self):
        name = self._current_name()
        if not name:
            QMessageBox.warning(self, '提示', '请先在左侧选择一张图片')
            return
        if self.images and self.images[0] == name:
            self.status_label.setText(f'{name} 已经是主图')
            return
        if name in self.images:
            self.images.remove(name)
        self.images.insert(0, name)
        self._persist()
        self._reload_list()
        self.status_label.setText(f'已将 {name} 设为主图（列表页缩略图取第一张）')

    def _open_zoom(self):
        name = self._current_name()
        if not name:
            return
        path = image_store.main_image_path(self.product_code, name)
        if not os.path.exists(path):
            QMessageBox.warning(self, '提示', '图片文件不存在（可能已被手工删除）')
            return
        ZoomImageDialog(path, self, style=self._style).exec()

    def _persist(self):
        """即时写回数据库，关窗即生效，无需额外保存动作。"""
        try:
            db.update_product_images(self.product_code, ','.join(self.images))
        except Exception as e:
            show_error(self, '保存失败', e)
