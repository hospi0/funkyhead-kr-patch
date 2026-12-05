# -*- coding: utf-8 -*-
"""고해상도 안티에일리어스 글자 → 16색 뱅크 번호 (2026-12-05, 하스피 «글자들 전부 고해상도 안티»)
  글자를 SCALE 배로 크게 그려 상자 평균으로 줄임 → 화소마다 덮임 비율(0~1)
  색 = 바탕 RGB 와 글자 RGB 를 비율로 섞은 뒤, 허용 번호 중 가장 가까운 팔레트 색
  테두리 = 큰 그림에서 두께만큼 넓힌 모양의 덮임 비율(바깥 고정 두께)"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SCALE = 8


def pal_rgb(cram16):
    p = np.asarray(cram16).astype(int)
    return np.stack([(p & 31) << 3, (p >> 5 & 31) << 3, (p >> 10 & 31) << 3], -1).astype(float)


def big(text, font, H, shear=0.0, vertical=False, gap=1):
    """큰 그림(불 배열, 높이 = H*SCALE). 세로면 글자마다 쌓음(글자 높이 = (H-gap*(n-1))/n)"""
    if vertical:
        n = len(text); hh = (H - gap * (n - 1)) / n
        parts = [big(c, font, hh) for c in text]
        W = max(p.shape[1] for p in parts); g = int(gap * SCALE)
        out = np.zeros((sum(p.shape[0] for p in parts) + g * (n - 1), W), bool); y = 0
        for p in parts:
            x = (W - p.shape[1]) // 2; out[y:y + p.shape[0], x:x + p.shape[1]] = p; y += p.shape[0] + g
        return out
    size = int(H * SCALE * 1.6)
    im = Image.new('L', (size * (len(text) + 2), size * 2), 0)
    ImageDraw.Draw(im).text((size // 2, size // 4), text, font=ImageFont.truetype(font, size), fill=255)
    a = np.asarray(im) > 127; ys, xs = np.nonzero(a); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    th = int(round(H * SCALE))
    img = Image.fromarray(a.astype(np.uint8) * 255).resize((max(1, round(a.shape[1] * th / a.shape[0])), th), Image.LANCZOS)
    if shear:
        pad = int(abs(shear) * th) + 2
        im2 = Image.new('L', (img.size[0] + 2 * pad, th), 0); im2.paste(img, (pad, 0))   # 양쪽 여유(기울이면 아래가 오른쪽으로 밀림 — 한쪽만 두면 잘림)
        img = im2.transform(im2.size, Image.AFFINE, (1, shear, 0, 0, 1, 0), Image.BICUBIC)
        a = np.asarray(img) > 127; xs = np.nonzero(a.any(0))[0]; return a[:, xs.min():xs.max() + 1]
    return np.asarray(img) > 127


def fit(a, maxw_px):
    """큰 그림 폭이 maxw_px*SCALE 넘으면 가로로만 좁힘"""
    mw = int(maxw_px * SCALE)
    if a.shape[1] <= mw:
        return a
    return np.asarray(Image.fromarray(a.astype(np.uint8) * 255).resize((mw, a.shape[0]), Image.LANCZOS)) > 127


def dilate(a, r):
    if r <= 0:
        return a
    return np.asarray(Image.fromarray(a.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * r + 1))) > 127


def cover(a, W, H, x, y):
    """큰 그림 a 를 작은 판(W×H)의 (x, y)(작은 화소, 소수 가능)에 놓았을 때 화소별 덮임 비율"""
    S = SCALE; canvas = np.zeros((H * S, W * S), float)
    ox, oy = int(round(x * S)), int(round(y * S))
    h, w = a.shape
    y0, x0 = max(0, oy), max(0, ox); y1, x1 = min(H * S, oy + h), min(W * S, ox + w)
    canvas[y0:y1, x0:x1] = a[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    return canvas.reshape(H, S, W, S).mean((1, 3))


def nearest(rgb, pal, allowed):
    al = list(allowed); P = pal[al]
    d = ((rgb[..., None, :] - P[None, None]) ** 2).sum(-1)
    return np.asarray(al)[d.argmin(-1)]


def compose(base, pal, allowed, body_a, body_rgb, edge_a=None, edge_rgb=None, transparent=None):
    """base 번호판 위에 테두리·몸통 섞어 그림. transparent=투명 번호(바탕이 투명이면 테두리 덮임 0.5 미만은 투명 유지)"""
    rgb = pal[base].copy()
    if edge_a is not None:
        e = edge_a[..., None]
        if transparent is not None:
            rgb = np.where(e >= 0.5, np.asarray(edge_rgb, float), rgb)
        else:
            rgb = rgb * (1 - e) + np.asarray(edge_rgb, float) * e
    b = body_a[..., None]
    rgb = rgb * (1 - b) + np.asarray(body_rgb, float) * b
    out = nearest(rgb, pal, allowed)
    touched = (body_a > 0.02) | ((edge_a >= 0.5) if (edge_a is not None and transparent is not None) else (edge_a > 0.02) if edge_a is not None else False)
    res = base.copy(); res[touched] = out[touched]
    return res
