#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OG 미리보기 이미지(1200x630) 생성 — og-cover.png (v2)"""
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "og-cover.png")

FR = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
FB = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.ttf"
if not os.path.exists(FB):
    FB = FR

ACCENT = "#1e3a8a"
SOFT = "#e7edff"
INK = "#101828"
MUTED = "#5b6784"
LIFE = "#0f766e"


def f(size, bold=False):
    return ImageFont.truetype(FB if bold else FR, size)


img = Image.new("RGB", (W, H), "#f6f7fb")
d = ImageDraw.Draw(img)
d.ellipse((-260, 330, 430, 1020), fill=SOFT)
d.ellipse((880, -300, 1480, 300), fill="#eef2ff")

d.rounded_rectangle((72, 64, 118, 110), 12, fill=ACCENT)
d.text((83, 71), "₩", font=f(30, True), fill="#ffffff")
d.text((132, 70), "알뜰폰 순위표", font=f(28, True), fill=INK)
d.text((132, 104), "사업자 공식 직영몰 직접 확인", font=f(18), fill=MUTED)

d.text((72, 168), "알뜰폰 요금제,", font=f(54, True), fill=INK)
d.text((72, 234), "할인 끝나면 얼마인지까지", font=f(54, True), fill=ACCENT)

d.rounded_rectangle((72, 330, 1128, 452), 18, fill="#ffffff", outline="#dfe5f2")
d.text((100, 348), "평생요금제 · 기간할인 · 정가로 나눠서", font=f(22), fill=MUTED)
d.text((100, 386), "월 10원 → 10개월 후 5,500원 · 24개월 월평균 3,213원", font=f(24, True), fill=INK)

d.rounded_rectangle((72, 482, 330, 542), 14, fill="#ecfdf5", outline="#99f6e4")
d.text((96, 499), "평생요금제 326건", font=f(20, True), fill=LIFE)
d.text((350, 499), "프리티 · 모빙 · LG헬로모바일 · SK세븐모바일", font=f(19), fill=MUTED)

d.text((72, 572), "회원가입 없음 · 개인정보 입력 없음", font=f(16), fill="#8a94a6")

img.save(OUT, optimize=True)
print("saved", OUT, os.path.getsize(OUT))
