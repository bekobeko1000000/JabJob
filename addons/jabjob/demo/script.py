"""The demo Vesume script of a candidate (used for the video captions and the transcript)."""

LANG_NAMES = {
    'en': {'ar': 'Arabic', 'en': 'English', 'fr': 'French', 'de': 'German', 'it': 'Italian', 'es': 'Spanish'},
    'ar': {'ar': 'عربي', 'en': 'إنجليزي', 'fr': 'فرنساوي', 'de': 'ألماني', 'it': 'إيطالي', 'es': 'إسباني'},
}
AREA_NAMES = {
    'area_heliopolis': 'Heliopolis', 'area_october': '6th of October', 'area_maadi': 'Maadi',
    'area_nasr_city': 'Nasr City', 'area_new_cairo': 'New Cairo', 'area_sheikh_zayed': 'Sheikh Zayed',
    'area_giza': 'Giza', 'area_zamalek': 'Zamalek', 'area_downtown_cairo': 'Downtown Cairo',
}


def vesume_script(content, cand):
    lang = cand['lang']
    names = LANG_NAMES[lang]
    langs = [names.get(code, code) for code, _lvl in cand['langs']]
    if lang == 'ar':
        langs_txt = ' و'.join(langs) if len(langs) < 3 else '، '.join(langs[:-1]) + ' و' + langs[-1]
        start = 'من بكرة' if cand.get('avail') != 'part_time' else 'بعد الضهر'
        return content.AR_SCRIPT.format(first=cand['name'].split()[0], story=cand['story'],
                                        langs_txt=langs_txt, start=start)
    langs_txt = ' and '.join(langs) if len(langs) < 3 else ', '.join(langs[:-1]) + ' and ' + langs[-1]
    role = cand['roles'][0].split(' / ')[0]
    return content.EN_SCRIPT.format(first=cand['name'].split()[0], role_lc=role.lower(),
                                    area=AREA_NAMES.get(cand['area'], 'Cairo'), story=cand['story'],
                                    langs_txt=langs_txt, start='within two weeks',
                                    article='an' if role[:1].lower() in 'aeiou' else 'a')
