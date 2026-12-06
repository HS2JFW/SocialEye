from app.analyzer.provinces import extract_provinces

# Strict Thai-only domestic markers (avoid generic words like "รัฐบาล", "ศาล", "ตำรวจ", "นายกฯ", "บาท"
# which frequently appear in translated foreign news e.g. "รัฐบาลสหรัฐฯ", "ศาลญี่ปุ่น").
STRICT_THAI_MARKERS = (
    "ประเทศไทย", "คนไทย", "ชาวไทย", "เมืองไทย", "สังคมไทย", "ของไทย", "ในไทย",
    "รัฐบาลไทย", "นายกฯ ไทย", "กทม", "กรุงเทพ", "ศูนย์คุณธรรม",
    "ป.ป.ช.", "ปปง.", "สตง.", "ดีเอสไอ", "กสทช.", "กกต.", "มหาดไทย",
    "อบต.", "อบจ.", "สน.", "สภ.", "ราชการไทย", "กองทัพไทย", "ศาลไทย", "ตำรวจไทย",
)

FOREIGN_URL_MARKERS = (
    "/world/", "/inter/", "/international/", "/foreign/", "/global/", "/abroad/",
)

FOREIGN_TEXT_MARKERS = (
    "ต่างประเทศ", "รอบโลก", "สหรัฐฯ", "สหรัฐอเมริกา", "อเมริกา", "วอชิงตัน", "เพนตากอน",
    "ทำเนียบขาว", "สภาคองเกรส", "วุฒิสภาสหรัฐ", "นิวยอร์ก", "แคลิฟอร์เนีย",
    "โดนัลด์ ทรัมป์", "ทรัมป์", "ไบเดน", "รัสเซีย", "มอสโก", "ปูติน", "เครมลิน", "ยูเครน", "เคียฟ", "เซเลนสกี",
    "อิสราเอล", "กาซา", "ปาเลสไตน์", "ฮามาส", "อิหร่าน", "เตหะราน", "เลบานอน", "ซีเรีย",
    "สหภาพยุโรป", "ยุโรป", "อังกฤษ", "ลอนดอน", "ฝรั่งเศส", "ปารีส", "เยอรมนี", "เบอร์ลิน",
    "สเปน", "อิตาลี", "สวิตเซอร์แลนด์", "เนเธอร์แลนด์", "สวีเดน", "นอร์เวย์", "โปแลนด์",
    "จีน", "ปักกิ่ง", "สี จิ้นผิง", "ญี่ปุ่น", "โตเกียว", "เกาหลีเหนือ", "เปียงยาง", "คิม จอง อึน",
    "เกาหลีใต้", "โซล", "ไต้หวัน", "ฮ่องกง", "อินเดีย", "ออสเตรเลีย", "แคนาดา", "บราซิล", "เม็กซิโก",
    "กัมพูชา", "พนมเปญ", "เมียนมา", "พม่า", "เนปิดอว์", "ลาว", "เวียงจันทน์", "เวียดนาม", "ฮานอย",
    "มาเลเซีย", "สิงคโปร์", "อินโดนีเซีย", "ฟิลิปปินส์", "ตุรกี", "ซาอุดีอาระเบีย",
    "สหประชาชาติ", "นาโต", "nato",
)


def is_foreign_only_news(url: str, title: str, text: str = "") -> bool:
    """Returns True when an item clearly covers foreign news with no Thai domestic context."""
    combined = f"{title} {text[:1000]}".lower()
    url_lower = (url or "").lower()

    # Any explicit Thai province or strict Thai domestic marker keeps the article
    if extract_provinces(f"{title} {text[:600]}"):
        return False
    if any(m in combined for m in STRICT_THAI_MARKERS):
        return False

    if any(u in url_lower for u in FOREIGN_URL_MARKERS):
        return True
    if any(f in combined for f in FOREIGN_TEXT_MARKERS):
        return True
    return False
