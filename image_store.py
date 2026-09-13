# -*- coding: utf-8 -*-
"""货品图片存储：压缩入库 + 磁盘读写。

设计前提：和田玉是「一物一件、看货成交」，单件图少，所以按商品编号建目录、
文件名用程序自增的序号即可，数据库里只存文件名列表，绝不存 BLOB。

为什么要压缩而不是原图直存：手机原图动辄 3~5MB，几十件就会把库目录撑大，
且列表滚动要读缩略图，原图解码会明显拖慢；压缩后主图约 200~400KB、缩略图约 20~40KB。
"""
import os
import shutil

from PIL import Image, ImageOps

import database as db


MAIN_LONG_EDGE = 1600   # 主图长边像素：够看清玉料纹理，又不至于体积失控
THUMB_LONG_EDGE = 320   # 缩略图长边：列表里按几十像素显示，留 3 倍余量给高分屏
MAIN_QUALITY = 82
THUMB_QUALITY = 75


def get_images_root():
    """图片根目录，与 customer.db、backups/ 同一套路径逻辑（打包版在 exe 同级目录）。"""
    return os.path.join(db.get_base_dir(), 'data', 'images')


def get_product_dir(product_code):
    return os.path.join(get_images_root(), str(product_code))


def _resize_to_long_edge(img, long_edge):
    """按长边等比缩放，原图不足长边则原样返回（不放大）。"""
    w, h = img.size
    longest = max(w, h)
    if longest <= long_edge:
        return img
    scale = long_edge / float(longest)
    new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    return img.resize(new_size, Image.LANCZOS)


def compress_image(src_path, dest_path, long_edge, quality):
    """把 src 压成 dest，返回压缩后字节数。

    exif_transpose 是必须的：手机竖拍照片的像素其实仍是横的，方向只记在 EXIF 里，
    不先纠正的话入库后大量照片会躺倒。
    """
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode != 'RGB':
            im = im.convert('RGB')
        im = _resize_to_long_edge(im, long_edge)
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        im.save(dest_path, 'JPEG', quality=quality, optimize=True)
    return os.path.getsize(dest_path)


def _next_index(product_dir):
    """扫描目录里已有的 <数字>.jpg，返回下一个可用序号（文件名由程序生成，不含逗号）。"""
    max_idx = 0
    if os.path.isdir(product_dir):
        for fn in os.listdir(product_dir):
            if fn.startswith('thumb_') or not fn.endswith('.jpg'):
                continue
            stem = fn[:-4]
            if stem.isdigit():
                max_idx = max(max_idx, int(stem))
    return max_idx + 1


def add_image(product_code, src_path):
    """压缩单张图片入库，返回 (文件名, 主图字节, 缩略图字节, 原图字节)。

    主图与缩略图同目录、同序号，缩略图前缀 thumb_，列表可按需只读小图。
    """
    product_dir = get_product_dir(product_code)
    os.makedirs(product_dir, exist_ok=True)
    idx = _next_index(product_dir)
    main_name = f'{idx}.jpg'
    thumb_name = f'thumb_{idx}.jpg'
    orig_bytes = os.path.getsize(src_path)
    main_bytes = compress_image(
        src_path, os.path.join(product_dir, main_name), MAIN_LONG_EDGE, MAIN_QUALITY)
    thumb_bytes = compress_image(
        src_path, os.path.join(product_dir, thumb_name), THUMB_LONG_EDGE, THUMB_QUALITY)
    return main_name, main_bytes, thumb_bytes, orig_bytes


def main_image_path(product_code, main_name):
    return os.path.join(get_product_dir(product_code), str(main_name))


def thumb_path(product_code, main_name):
    return os.path.join(get_product_dir(product_code), f'thumb_{main_name}')


def delete_image(product_code, main_name):
    """删除主图及配套缩略图；文件可能已被用户手工删掉，缺失时静默跳过。"""
    for p in (main_image_path(product_code, main_name), thumb_path(product_code, main_name)):
        try:
            if os.path.exists(p):
                os.remove(p)
        except OSError:
            pass


def delete_product_images(product_code):
    """删除整件货品的图片目录（删商品时调用，避免留下孤儿图片白占盘）。"""
    d = get_product_dir(product_code)
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
