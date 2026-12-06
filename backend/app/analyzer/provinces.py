import re
from typing import List, Optional

THAI_PROVINCES = [
    "กรุงเทพมหานคร", "กระบี่", "กาญจนบุรี", "กาฬสินธุ์", "กำแพงเพชร",
    "ขอนแก่น", "จันทบุรี", "ฉะเชิงเทรา", "ชลบุรี", "ชัยนาท",
    "ชัยภูมิ", "ชุมพร", "เชียงราย", "เชียงใหม่", "ตรัง",
    "ตราด", "ตาก", "นครนายก", "นครปฐม", "นครพนม",
    "นครราชสีมา", "นครศรีธรรมราช", "นครสวรรค์", "นนทบุรี", "นราธิวาส",
    "น่าน", "บึงกาฬ", "บุรีรัมย์", "ปทุมธานี", "ประจวบคีรีขันธ์",
    "ปราจีนบุรี", "ปัตตานี", "พระนครศรีอยุธยา", "พะเยา", "พังงา",
    "พัทลุง", "พิจิตร", "พิษณุโลก", "เพชรบุรี", "เพชรบูรณ์",
    "แพร่", "ภูเก็ต", "มหาสารคาม", "มุกดาหาร", "แม่ฮ่องสอน",
    "ยโสธร", "ยะลา", "ร้อยเอ็ด", "ระนอง", "ระยอง",
    "ราชบุรี", "ลพบุรี", "ลำปาง", "ลำพูน", "เลย",
    "ศรีสะเกษ", "สกลนคร", "สงขลา", "สตูล", "สมุทรปราการ",
    "สมุทรสงคราม", "สมุทรสาคร", "สระแก้ว", "สระบุรี", "สิงห์บุรี",
    "สุโขทัย", "สุพรรณบุรี", "สุราษฎร์ธานี", "สุรินทร์", "หนองคาย",
    "หนองบัวลำภู", "อ่างทอง", "อำนาจเจริญ", "อุดรธานี", "อุตรดิตถ์",
    "อุทัยธานี", "อุบลราชธานี"
]

THAI_PROVINCE_SET = set(THAI_PROVINCES)

# Short names / common aliases
ALIASES = {
    "กทม": "กรุงเทพมหานคร",
    "กทม.": "กรุงเทพมหานคร",
    "กรุงเทพ": "กรุงเทพมหานคร",
    "โคราช": "นครราชสีมา",
    "อยุธยา": "พระนครศรีอยุธยา",
    "แปดริ้ว": "ฉะเชิงเทรา",
    "ปากน้ำ": "สมุทรปราการ"
}


def extract_provinces(text: str) -> List[str]:
    """Extracts all distinct Thai provinces mentioned in text, ordered by first appearance."""
    if not text:
        return []

    matches: list[tuple[int, str]] = []
    seen = set()

    for alias, standard_name in ALIASES.items():
        m = re.search(r'(?:^|\s|จ\.|จังหวัด)' + re.escape(alias), text)
        if m and standard_name not in seen:
            seen.add(standard_name)
            matches.append((m.start(), standard_name))

    for province in THAI_PROVINCES:
        pattern = r'(?:จังหวัด|จ\.)?' + re.escape(province)
        m = re.search(pattern, text)
        if m and province not in seen:
            seen.add(province)
            matches.append((m.start(), province))

    matches.sort(key=lambda item: item[0])
    return [prov for _, prov in matches]


def normalize_provinces(raw_list: Optional[List[str]], fallback_text: str = "") -> List[str]:
    """Normalizes LLM-returned province names and merges regex-extracted Thai provinces."""
    result: List[str] = []
    seen = set()

    if isinstance(raw_list, list):
        for item in raw_list:
            if not isinstance(item, str):
                continue
            cleaned = re.sub(r'^(จังหวัด|จ\.)\s*', '', item.strip()).strip()
            if not cleaned or cleaned in ("ระดับประเทศ", "หลายจังหวัด", "ต่างประเทศ", "ไม่ระบุ"):
                continue
            mapped = ALIASES.get(cleaned, cleaned)
            if mapped in THAI_PROVINCE_SET and mapped not in seen:
                seen.add(mapped)
                result.append(mapped)

    for prov in extract_provinces(fallback_text):
        if prov not in seen:
            seen.add(prov)
            result.append(prov)

    return result


def extract_province(text: str) -> str:
    """Finds the first Thai province mentioned in text, or returns 'ระดับประเทศ'."""
    provs = extract_provinces(text)
    return provs[0] if provs else "ระดับประเทศ"
