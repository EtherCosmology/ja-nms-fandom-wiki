"""
NMS の言語データ (MXML) から、英語・日本語の対応表 (TSV) を作る。

  既定 (パッチノート翻訳用):  形式：英語<TAB>日本語<TAB>// ID
  --raw （変換なし）       :  形式：ID<TAB>日本語<TAB>英語

  python make_tsv.py <MXMLのフォルダ> <出力.tsv>
"""
import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

# =============================================================================
# 変換表 (ここだけ直せば変換内容を変えられる)
#   (パターン, 置換) の並び。パターンは Python の正規表現、置換の \1 は括弧の中身。
#   上の行から順に適用するので、順序に意味がある (改行の規則は最後に置くこと)。
# =============================================================================
CONVERSION_TABLE = [
    # --- 操作案内 ---
    ("<IMG>INVENTORY<>",           "{{BTN|アイテムケース}}"),
    ("<IMG>QUICK_MENU<>",          "{{BTN|クイックメニュー}}"),
    ("<IMG>QUICK_MEN<>",           "{{BTN|クイックメニュー}}"),  # 綴り間違い
    ("<IMG>BUILD_MENU<>",          "{{BTN|ビルドメニュー}}"),
    ("<IMG>OPTIONS<>",             "{{BTN|ディスカバリー}}"),
    ("<IMG>FE_ALT1<>",             "{{BTN|インタラクト}}"),
    ("<IMG>REPAIR<>",              "{{BTN|インタラクト}}"),
    ("<IMG>INTERACT<>",            "{{BTN|インタラクト}}"),
    ("<IMG>RELOAD<>",              "{{BTN|リロード}}"),
    ("<IMG>JUMP<>",                "{{BTN|スーツジャンプ}}"),
    ("<IMG>SPACEROLL<>",           "{{BTN|スーツジャンプ}}"),
    ("<IMG>LOOK<>",                "{{BTN|ズーム}}"),
    ("<IMG>AIM<>",                 "{{BTN|ズーム}}"),
    ("<IMG>PIN<>",                 "{{BTN|武器モード変更}}"),
    ("<IMG>BINOCSCAN<>",           "{{BTN|分析}}"),
    ("<IMG>ZOOM<>",                "{{BTN|ズーム倍率変更}}"),
    ("<IMG>ATTACK<>",              "{{BTN|スーツ射撃}}"),
    ("<IMG>MELEE<>",               "{{BTN|スーツ近接}}"),
    ("<IMG>SCAN<>",                "{{BTN|スキャン}}"),
    ("<IMG>SHIPSCAN<>",            "{{BTN|スキャン}}"),
    ("<IMG>VEHICLESCAN<>",         "{{BTN|スキャン}}"),
    ("<IMG>CYCLEWEAPON<>",         "{{BTN|武器モード変更}}"),
    ("<IMG>ALTATTACK<>",           "{{BTN|サブ武器使用}}"),
    ("<IMG>ALTATACK<>",            "{{BTN|サブ武器使用}}"),      # 綴り間違い
    ("<IMG>ALTATATACK<>",          "{{BTN|サブ武器使用}}"),      # 綴り間違い
    ("<IMG>CYCLEALTWEAPON<>",      "{{BTN|サブ武器変更}}"),
    ("<IMG>SHIPFIRE<>",            "{{BTN|宇宙船射撃}}"),
    ("<IMG>BOOST<>",               "{{BTN|宇宙船ブースト}}"),
    ("<IMG>THRUST<>",              "{{BTN|宇宙船加速}}"),
    ("<IMG>AUTOFOLLOW<>",          "{{BTN|宇宙船減速}}"),
    ("<IMG>EXITSHIP<>",            "{{BTN|宇宙船降りる}}"),
    ("<IMG>LANDSHIP<>",            "{{BTN|インタラクト}}"),
    ("<IMG>PULSEJUMP<>",           "{{BTN|パルスジャンプ}}"),
    ("<IMG>SHIPCYCLEWEAPON<>",     "{{BTN|武器モード変更}}"),
    ("<IMG>EXOBOOST<>",            "{{BTN|エクソブースト}}"),
    ("<IMG>EXOJUMP<>",             "{{BTN|エクソジャンプ}}"),
    ("<IMG>SOLARSYS_TOGGLEMAP<>",  "{{BTN|星系マップ}}"),

    # 細かなUI操作
    ("<IMG>SELECT<>",              "{{BTN|インタラクト}}"),
    ("<IMG>DISCARD<>",             "{{BTN|ズーム倍率変更}}"),
    ("<IMG>TRANSFER<>",            "{{BTN|武器モード変更}}"),
    ("<IMG>BRAKE<>",               "{{BTN|宇宙船減速}}"),
    # {"<IMG>GALAXYHOME<>",        ""},  # GALAXYMAP:現在地点に戻る
    # {"<IMG>GALAXY_NAV_R<>",      ""},  # GALAXYMAP:移動R
    # {"<IMG>GALAXY_NAV_L<>",      ""},  # GALAXYMAP:移動
    # {"<IMG>DESELECT<>",          ""},  # GALAXYMAP:終了
    # ("<IMG>TECHMENU<>",          ""),  # アイテムケースでテクノロジー作成作成
    # ("<IMG>PRODMENU<>",          ""),  # アイテムケースでアイテム作成
    # ("<IMG>DECONSTRUCT<>",       ""),  # 建築パーツの移動
    # ("<IMG>PIN_BUILD<>",         ""),  # 建設の設計図をピン留めする
    # ("<IMG>CC_CAMROT<>",         ""),  # 星系マップを回転する

    # --- 記号 ---
    ("<GAP>",                      "{{SLASH}}"),
    ("<IMG>SLASH<>",               "{{SLASH}}"),
    ("<IMG>TICK<>",                "{{TICK}}"),
    ("<IMG>NOTICK<>",              "{{NOTICK}}"),
    ("<IMG>UNITS<>",               "{{ユニット}}"),
    ("<IMG>PR_0<>",                "{{グリフ|0}}"),
    ("<IMG>PR_1<>",                "{{グリフ|1}}"),
    ("<IMG>PR_2<>",                "{{グリフ|2}}"),
    ("<IMG>PR_3<>",                "{{グリフ|3}}"),
    ("<IMG>PR_4<>",                "{{グリフ|4}}"),
    ("<IMG>PR_5<>",                "{{グリフ|5}}"),
    ("<IMG>PR_6<>",                "{{グリフ|6}}"),
    ("<IMG>PR_7<>",                "{{グリフ|7}}"),
    ("<IMG>PR_8<>",                "{{グリフ|8}}"),
    ("<IMG>PR_9<>",                "{{グリフ|9}}"),
    ("<IMG>PR_10<>",               "{{グリフ|A}}"),
    ("<IMG>PR_11<>",               "{{グリフ|B}}"),
    ("<IMG>PR_12<>",               "{{グリフ|C}}"),
    ("<IMG>PR_13<>",               "{{グリフ|D}}"),
    ("<IMG>PR_14<>",               "{{グリフ|E}}"),
    ("<IMG>PR_15<>",               "{{グリフ|F}}"),
    ("<IMG>BULLETPOINT<>",         "・"),  # 中点

    # --- 演出 ---
    ("<AUDIO>([^<>]*)<>",          r"(効果音:\1)"),
    ("<DELAY>([^<>]*)<>",          r"(間:\1s)"),

    # --- カラー ---
    ("<HIGHLIGHT>([^<>]*)<>",      r"{{Em|<b>\1</b>|White}}"),
    ("<TITLE>([^<>]*)<>",          r"{{Em|<b>\1</b>|White}}"),
    ("<VAL_ON>([^<>]*)<>",         r"{{Em|\1|White}}"),
    ("<TECHNOLOGY>([^<>]*)<>",     r"{{Em|\1|Blue}}"),
    ("<EARTH>([^<>]*)<>",          r"{{Em|\1|Blue}}"),
    ("<STELLAR>([^<>]*)<>",        r"{{Em|\1|Yellow}}"),
    ("<TRADEABLE>([^<>]*)<>",      r"{{Em|\1|Green}}"),
    ("<TRADE>([^<>]*)<>",          r"{{Em|\1|Green}}"),
    ("<FUEL>([^<>]*)<>",           r"{{Em|\1|Red}}"),
    ("<RED>([^<>]*)<>",            r"{{Em|\1|StrongRed}}"),
    ("<COMMODITY>([^<>]*)<>",      r"{{Em|\1|Orange}}"),
    ("<SPECIAL>([^<>]*)<>",        r"{{Em|\1|Purple}}"),
    ("<RARE>([^<>]*)<>",           r"{{Em|\1|Purple}}"),
    ("<TRANS_TRA>([^<>]*)<>",      r"{{Em|\1|Green}}"),
    ("<TRANS_WAR>([^<>]*)<>",      r"{{Em|\1|Red}}"),
    ("<TRANS_EXP>([^<>]*)<>",      r"{{Em|\1|Purple}}"),
    ("<MISSIONPRIMARY>([^<>]*)<>", ""),

    # --- 改行 (必ず最後) ---
    ("<NEWLINE>",                  "<br>"),
    ("\r\n",                       "<br>"),   # 「\r\n」がWinの正式な改行
    ("\n\r",                       "<br>"),   # 稀に逆順もある ※「\r\n」のあとに残っていたら
    ("[\r\n]",                     "<br>"),   # 稀に片方だけもある ※組になる改行のあとに残っていたら
]

# 変換表を読み込み時に一度だけコンパイルする。
# 先頭が「<」のパターンは、「<」を含まない文では当たらないので、その文では飛ばす (速度のため)。
_RULES = [(re.compile(p), r, p.startswith("<")) for p, r in CONVERSION_TABLE]


def convert(text):
    """英語・日本語の文を、変換表で変換する。"""
    has_lt = "<" in text
    for regex, repl, needs_lt in _RULES:
        if needs_lt and not has_lt:
            continue
        text = regex.sub(repl, text)
    return text


def tidy(s):
    """TSV の1項目に収まるようにする。変換表で消えなかったタブ・改行が残っていたときだけ作用する。"""
    return s.replace("\t", " ").replace("\r", "").replace("\n", "\\n")


# ------------------------------------------------------------ MXML の読み込み --

def order_key(path):
    """読み込み順: LOC1 と UPDATE3 を先頭、次に LOC2〜9、最後に LOC10 以降。
    後から読んだファイルが同じ ID を上書きする。"""
    m = re.match(r"NMS_(LOC|UPDATE)(\d+)_", path.name)
    kind, n = m.group(1), int(m.group(2))
    if (kind, n) in (("LOC", 1), ("UPDATE", 3)):
        group = 0
    elif kind == "LOC" and n < 10:
        group = 1
    else:
        group = 2
    return (group, kind, n)


def read_entries(path, column):
    """MXML を先頭から順に読み、(ID, 指定した言語の文) を返す。"""
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag == "Property" and el.get("value") == "TkLocalisationEntry":
            fields = {c.get("name"): c.get("value") for c in el}
            yield fields["Id"], fields.get(column, "")
            el.clear()  # 処理済みの要素を捨ててメモリを節約


def load_language(folder, file_lang, column):
    """file_lang はファイル名の言語名(JAPANESE)、column は列名(Japanese)。"""
    pattern = re.compile(rf"NMS_(LOC|UPDATE)\d+_{file_lang}\.MXML$")
    files = sorted((p for p in Path(folder).iterdir() if pattern.match(p.name)),
                   key=order_key)
    table = {}
    for path in files:
        for id_, text in read_entries(path, column):
            if text:                 # 空の値で既存の値を消さない
                table[id_] = text    # 新しいファイルのデータで上書き
    return table


# ------------------------------------------------------------------ 出力 --

def main(folder, out_path, raw=False):
    ja = load_language(folder, "JAPANESE", "Japanese")
    en = load_language(folder, "ENGLISH", "English")
    ids = list(dict.fromkeys([*en, *ja]))  # 英語の出現順を優先。日本語だけの ID は末尾
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        for id_ in ids:
            e, j = en.get(id_, ""), ja.get(id_, "")
            if raw:
                f.write(f"{id_}\t{tidy(j)}\t{tidy(e)}\n")
            else:
                f.write(f"{tidy(convert(e))}\t{tidy(convert(j))}\t// {id_}\n")
    print(f"{len(ids)} 件 (日本語 {len(ja)}, 英語 {len(en)}) -> {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", help="MXML のあるフォルダ")
    ap.add_argument("out", help="出力する TSV")
    ap.add_argument("--raw", action="store_true", help="ID<TAB>日本語<TAB>英語、変換なし")
    a = ap.parse_args()
    main(a.folder, a.out, a.raw)
