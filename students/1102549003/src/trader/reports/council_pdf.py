"""Render the read-only report with an embedded Korean font and vector chart."""
from __future__ import annotations

import math
import os
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape, quoteattr

from reportlab.graphics.shapes import Drawing, Line, PolyLine
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate

from .council_research import public_link
from .sample_evidence import ARCHIVE_KIND

_LOCK = threading.Lock()
_FONT_NAME = 'TicklabKorean'
_SYSTEM_FONT_PATHS = (
    '/System/Library/Fonts/Supplemental/AppleGothic.ttf',
    '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
    'C:/Windows/Fonts/malgun.ttf',
)
_BUNDLED_FONT_PATH = Path(__file__).resolve().parent / 'fonts' / 'NanumGothic-Regular.ttf'
_INK = colors.HexColor('#182D39')
_MUTED = colors.HexColor('#516671')
_ACCENT = colors.HexColor('#137A70')


def _korean_font():
    paths = (os.getenv('TICKLAB_KOREAN_FONT'), *_SYSTEM_FONT_PATHS, _BUNDLED_FONT_PATH)
    with _LOCK:
        if _FONT_NAME in pdfmetrics.getRegisteredFontNames():
            return _FONT_NAME
        for path in paths:
            if not path or not Path(path).is_file():
                continue
            try:
                pdfmetrics.registerFont(TTFont(_FONT_NAME, str(path)))
                return _FONT_NAME
            except TTFError:
                continue
    raise ValueError('TICKLAB_KOREAN_FONT에 한글 TrueType 글꼴을 지정하거나 동봉된 NanumGothic-Regular.ttf 파일을 복원해 주세요.')


def _text(value):
    return escape(str(value or '').replace('\x00','')).replace('\n','<br/>')


def chart_values(snapshot):
    rows = snapshot.get('bars') or snapshot.get('candles') or snapshot.get('closes') or []
    values = []
    for row in rows[-60:]:
        value = row.get('close', row.get('closePrice')) if isinstance(row,dict) else row
        try:
            num = float(value)
        except (TypeError, ValueError):
            continue
        if num > 0 and math.isfinite(num):
            values.append(num)
    return values


def _chart(values):
    width,height = 470,68
    drawing = Drawing(width,height)
    for y in (5,34,63):
        drawing.add(Line(0,y,width,y,strokeColor=colors.HexColor('#DCE6E6'),strokeWidth=0.55))
    low,high = min(values),max(values)
    points = []
    for i, val in enumerate(values):
        y = 34 if high == low else 6 + 56 * (val-low)/(high-low)
        points.extend((i*width/(len(values)-1),y))
    drawing.add(PolyLine(points,strokeColor=_ACCENT,strokeWidth=1.8))
    return drawing


def render_pdf(path, job, report, sources, warnings, snapshot):
    english = job.get('language') == 'en'
    sample = job.get('data_source') == 'sample'
    def label_text(ko, en):
        return en if english else ko
    font = _korean_font()
    def style(key, size, leading, color, before=0, after=0):
        return ParagraphStyle(key,fontName=font,fontSize=size,leading=leading,textColor=color,
                              wordWrap=None if english else 'CJK',spaceBefore=before,spaceAfter=after)
    title = style('title',22,32,_INK,after=5)
    header = style('heading',14,22,_INK,before=12,after=3)
    body = style('body',10.5,17,_INK,after=4)
    small = style('small',9,14,_MUTED,after=5)
    label = style('label',9,13,_ACCENT,after=3)
    document = SimpleDocTemplate(str(path),pagesize=A4,leftMargin=21*mm,rightMargin=21*mm,
                                 topMargin=24*mm,bottomMargin=20*mm,
                                 title=report['title'],author='Ticklab')
    story = []
    provenance = (label_text('샘플 모의 시세', 'Simulated sample prices') if sample
                  else label_text('토스 시세', 'Toss market data'))
    story.append(Paragraph(label_text('기업 분석 리포트', 'Company research') + '  /  ' + provenance
                           + label_text(' · AI 분석', ' · AI analysis'),label))
    story.append(Paragraph(_text(report['title']),title))
    created = datetime.fromisoformat(job['created_at']).astimezone(ZoneInfo('Asia/Seoul'))
    story.append(Paragraph(_text(f"{job['name']}  ·  {job['market']} {job['symbol']}  ·  {label_text('작성', 'Prepared')} {created:%Y.%m.%d %H:%M} KST"),small))
    story.append(Paragraph(_text(report['summary']),body))
    values = chart_values(snapshot)
    if len(values)>1:
        asof = ''
        if isinstance(snapshot.get('time'), (int, float)):
            market_zone = ZoneInfo('Asia/Seoul' if job['market']=='KR' else 'America/New_York')
            last = datetime.fromtimestamp(snapshot['time'],market_zone)
            asof = label_text(f'{last:%Y.%m.%d %H:%M %Z} 기준 · ', f'As of {last:%Y-%m-%d %H:%M %Z} · ')
        currency = snapshot.get('currency') or ('KRW' if job['market']=='KR' else 'USD')
        caption = label_text(f"최근 {len(values)}개 봉 · 최저 {min(values):,.2f} / 최고 {max(values):,.2f}",
                             f"Last {len(values)} bars · Low {min(values):,.2f} / High {max(values):,.2f}")
        chart_title = label_text('모의 종가 추이', 'Simulated closing prices') if sample else label_text('종가 추이','Closing prices')
        story.append(KeepTogether([Paragraph(chart_title,header), _chart(values),
                     Paragraph(_text(f"{asof}{caption} {currency}"),small)]))
    for section in report.get('sections',[]):
        heading = Paragraph(_text(section['heading']),header)
        paragraph = Paragraph(_text(section['text']),body)
        refs = ' · '.join(str(s) for s in section.get('source_ids',[]))
        story.extend([heading,paragraph])
        if refs:
            story.append(Paragraph(label_text('근거  ', 'Sources  ')+_text(refs),small))
    if warnings:
        story.extend([Paragraph(label_text('자료 범위', 'Data coverage'),header),Paragraph(_text('\n'.join(warnings)),small)])
    story.append(Paragraph(label_text('근거와 출처', 'Sources and references'),header))
    for source in sources:
        url = source.get('url','')
        caption = _text(f"[{source['id']}] {source['title']}")
        if public_link(url):
            caption = '<a href='+quoteattr(url)+' color="#126D67"><u>'+caption+'</u></a>'
        kinds = {ARCHIVE_KIND:'Archived issuer document', 'SEC 재무공시':'SEC financial filing', 'OpenDART 재무공시':'OpenDART financial filing',
                 '뉴스 원문':'Original article', '뉴스 검색 발췌 · 원문 미확인':'News excerpt · original unverified'}
        description = [label_text(source['kind'], kinds.get(source['kind'],source['kind'])),
                       source.get('date') or label_text('발행일 미확인','Publication date unavailable')]
        if source['kind'] in (ARCHIVE_KIND, 'SEC 재무공시','OpenDART 재무공시'):
            description.append(source['text'])
        if source.get('fetched_at'):
            description.append(label_text('수집 ', 'Retrieved ')+source['fetched_at'])
        story.append(KeepTogether([Paragraph(caption,body),Paragraph(_text(' · '.join(description)),small)]))
    if not sources:
        story.append(Paragraph(label_text('확인된 외부 출처가 없습니다.', 'No verified external sources were available.'),small))

    def page(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#BFCFCE'))
        canvas.line(21*mm, A4[1]-16*mm, A4[0]-21*mm, A4[1]-16*mm)
        canvas.setFillColor(_ACCENT)
        canvas.setFont('Helvetica-Bold',10)
        canvas.drawString(21*mm,A4[1]-13*mm,'TICKLAB')
        canvas.setFont(font,8)
        canvas.setFillColor(_MUTED)
        canvas.drawString(21*mm,11*mm,label_text('Ticklab  /  기업 리포트','Ticklab  /  Company report'))
        canvas.drawRightString(A4[0]-21*mm,11*mm,str(doc.page))
    document.build(story,onFirstPage=page,onLaterPages=page)
