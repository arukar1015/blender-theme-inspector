bl_info = {
    "name": "Theme Inspector",
    "author": "Antigravity",
    "version": (1, 0),
    "blender": (5, 2, 0),
    "location": "N-Panel > テーマ タブ",
    "description": "マウスホバーで対応するテーマプロパティのパスと色を表示",
    "category": "Interface",
}

import bpy
import blf
import gpu
from gpu_extras.batch import batch_for_shader


# =============================================================
# グローバル状態
# =============================================================

class _InspectorState:
    active      = False
    mouse_x     = 0
    mouse_y     = 0
    area_type   = ""
    region_type = ""
    draw_handles = {}

_st = _InspectorState()


# =============================================================
# テーママッピング
# (area_type, region_type) -> [(表示名, テーマパス, getter)]
# =============================================================

def _g(fn):
    """カラーgetter のエラーセーフラッパー"""
    def _inner(theme):
        try:
            v = fn(theme)
            return tuple(v) if v is not None else None
        except Exception:
            return None
    return _inner


THEME_MAP = {
    # -- 3Dビューポート (メインエリアは非表示、パネル系のみ) --
    ("VIEW_3D", "HEADER"): [
        ("ヘッダー背景",     "view_3d.space.header",                 _g(lambda t: t.view_3d.space.header)),
        ("ヘッダーテキスト", "view_3d.space.header_text",            _g(lambda t: t.view_3d.space.header_text)),
        ("ヘッダー強調",     "view_3d.space.header_text_hi",         _g(lambda t: t.view_3d.space.header_text_hi)),
    ],
    ("VIEW_3D", "TOOL_HEADER"): [
        ("ツールヘッダー背景",     "view_3d.space.header",       _g(lambda t: t.view_3d.space.header)),
        ("ツールヘッダーテキスト", "view_3d.space.header_text",  _g(lambda t: t.view_3d.space.header_text)),
    ],
    ("VIEW_3D", "UI"): [
        ("パネル背景",       "view_3d.space.panelcolors.back",       _g(lambda t: t.view_3d.space.panelcolors.back)),
        ("パネルヘッダー",   "view_3d.space.panelcolors.header",     _g(lambda t: t.view_3d.space.panelcolors.header)),
        ("パネルサブ背景",   "view_3d.space.panelcolors.sub_back",   _g(lambda t: t.view_3d.space.panelcolors.sub_back)),
        # ウィジェット (数値フィールド)
        ("数値フィールド",   "user_interface.wcol_num.inner",        _g(lambda t: t.user_interface.wcol_num.inner)),
        ("数値フィールド(選択)", "user_interface.wcol_num.inner_sel",_g(lambda t: t.user_interface.wcol_num.inner_sel)),
        ("数値テキスト",     "user_interface.wcol_num.text",         _g(lambda t: t.user_interface.wcol_num.text)),
        ("スライダー",       "user_interface.wcol_numslider.inner",  _g(lambda t: t.user_interface.wcol_numslider.inner)),
        ("スライダー(選択)", "user_interface.wcol_numslider.inner_sel",_g(lambda t: t.user_interface.wcol_numslider.inner_sel)),
    ],
    ("VIEW_3D", "TOOLS"): [
        ("パネル背景",       "view_3d.space.panelcolors.back",       _g(lambda t: t.view_3d.space.panelcolors.back)),
        ("ヘッダー背景",     "view_3d.space.header",                 _g(lambda t: t.view_3d.space.header)),
    ],
    # ポップアップメニュー (右クリック・Shift+A 等)
    ("VIEW_3D", "TEMPORARY"): [
        ("メニュー背景",     "user_interface.wcol_menu_back.inner",     _g(lambda t: t.user_interface.wcol_menu_back.inner)),
        ("メニュー項目",     "user_interface.wcol_menu_item.inner_sel", _g(lambda t: t.user_interface.wcol_menu_item.inner_sel)),
        ("メニューテキスト", "user_interface.wcol_menu_item.text",      _g(lambda t: t.user_interface.wcol_menu_item.text)),
        ("パイメニュー背景", "user_interface.wcol_pie_menu.inner",      _g(lambda t: t.user_interface.wcol_pie_menu.inner)),
        ("ポップアップBG",   "user_interface.wcol_box.inner",           _g(lambda t: t.user_interface.wcol_box.inner)),
    ],
    # -- プロパティ --
    ("PROPERTIES", "WINDOW"): [
        ("背景",             "properties.space.back",                _g(lambda t: t.properties.space.back)),
        ("パネル背景",       "properties.space.panelcolors.back",    _g(lambda t: t.properties.space.panelcolors.back)),
        ("パネルヘッダー",   "properties.space.panelcolors.header",  _g(lambda t: t.properties.space.panelcolors.header)),
        ("パネルサブ背景",   "properties.space.panelcolors.sub_back",_g(lambda t: t.properties.space.panelcolors.sub_back)),
        # ウィジェット (数値フィールド)
        ("数値フィールド",   "user_interface.wcol_num.inner",        _g(lambda t: t.user_interface.wcol_num.inner)),
        ("数値フィールド(選択)", "user_interface.wcol_num.inner_sel",_g(lambda t: t.user_interface.wcol_num.inner_sel)),
        ("数値テキスト",     "user_interface.wcol_num.text",         _g(lambda t: t.user_interface.wcol_num.text)),
        ("スライダー",       "user_interface.wcol_numslider.inner",  _g(lambda t: t.user_interface.wcol_numslider.inner)),
        ("スライダー(選択)", "user_interface.wcol_numslider.inner_sel",_g(lambda t: t.user_interface.wcol_numslider.inner_sel)),
    ],
    ("PROPERTIES", "HEADER"): [
        ("ヘッダー背景",     "properties.space.header",              _g(lambda t: t.properties.space.header)),
        ("ヘッダーテキスト", "properties.space.header_text",         _g(lambda t: t.properties.space.header_text)),
    ],
    ("PROPERTIES", "UI"): [
        ("パネル背景",       "properties.space.panelcolors.back",    _g(lambda t: t.properties.space.panelcolors.back)),
    ],
    # -- アウトライナー --
    ("OUTLINER", "WINDOW"): [
        ("背景",             "outliner.space.back",                  _g(lambda t: t.outliner.space.back)),
        ("選択ハイライト",   "outliner.selected_highlight",          _g(lambda t: t.outliner.selected_highlight)),
        ("アクティブ",       "outliner.active",                      _g(lambda t: t.outliner.active)),
        ("一致",             "outliner.match",                       _g(lambda t: t.outliner.match)),
    ],
    ("OUTLINER", "HEADER"): [
        ("ヘッダー背景",     "outliner.space.header",                _g(lambda t: t.outliner.space.header)),
        ("ヘッダーテキスト", "outliner.space.header_text",           _g(lambda t: t.outliner.space.header_text)),
    ],
    # -- ノードエディター --
    ("NODE_EDITOR", "WINDOW"): [
        ("背景",             "node_editor.space.back",               _g(lambda t: t.node_editor.space.back)),
        ("グリッド",         "node_editor.grid",                     _g(lambda t: t.node_editor.grid)),
        ("ノード背景",       "node_editor.node_backdrop",            _g(lambda t: t.node_editor.node_backdrop)),
        ("ワイヤー",         "node_editor.wire",                     _g(lambda t: t.node_editor.wire)),
        ("ワイヤー内部",     "node_editor.wire_inner",               _g(lambda t: t.node_editor.wire_inner)),
        ("ワイヤー選択",     "node_editor.wire_select",              _g(lambda t: t.node_editor.wire_select)),
    ],
    ("NODE_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "node_editor.space.header",             _g(lambda t: t.node_editor.space.header)),
        ("ヘッダーテキスト", "node_editor.space.header_text",        _g(lambda t: t.node_editor.space.header_text)),
    ],
    ("NODE_EDITOR", "UI"): [
        ("パネル背景",       "node_editor.space.panelcolors.back",   _g(lambda t: t.node_editor.space.panelcolors.back)),
        # ウィジェット
        ("数値フィールド",   "user_interface.wcol_num.inner",        _g(lambda t: t.user_interface.wcol_num.inner)),
        ("スライダー",       "user_interface.wcol_numslider.inner",  _g(lambda t: t.user_interface.wcol_numslider.inner)),
    ],
    # -- 画像/UVエディター --
    ("IMAGE_EDITOR", "WINDOW"): [
        ("背景",             "image_editor.space.back",              _g(lambda t: t.image_editor.space.back)),
        ("スコープ背景",     "image_editor.scope_back",              _g(lambda t: t.image_editor.scope_back)),
    ],
    ("IMAGE_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "image_editor.space.header",            _g(lambda t: t.image_editor.space.header)),
        ("ヘッダーテキスト", "image_editor.space.header_text",       _g(lambda t: t.image_editor.space.header_text)),
    ],
    # -- ドープシート/タイムライン --
    ("DOPESHEET_EDITOR", "WINDOW"): [
        ("背景",             "dopesheet_editor.space.back",          _g(lambda t: t.dopesheet_editor.space.back)),
        ("チャンネル",       "dopesheet_editor.channels",            _g(lambda t: t.dopesheet_editor.channels)),
        ("チャンネル選択",   "dopesheet_editor.channels_selected",   _g(lambda t: t.dopesheet_editor.channels_selected)),
        ("キーフレーム",     "dopesheet_editor.keytype_keyframe_border", _g(lambda t: t.dopesheet_editor.keytype_keyframe_border)),
        ("ブレークダウン",   "dopesheet_editor.keytype_breakdown_border",_g(lambda t: t.dopesheet_editor.keytype_breakdown_border)),
    ],
    ("DOPESHEET_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "dopesheet_editor.space.header",        _g(lambda t: t.dopesheet_editor.space.header)),
        ("ヘッダーテキスト", "dopesheet_editor.space.header_text",   _g(lambda t: t.dopesheet_editor.space.header_text)),
    ],
    # -- ビデオシーケンサー --
    ("SEQUENCE_EDITOR", "WINDOW"): [
        ("背景",             "sequence_editor.space.back",           _g(lambda t: t.sequence_editor.space.back)),
        ("グリッド",         "sequence_editor.grid",                 _g(lambda t: t.sequence_editor.grid)),
        ("プレビュー背景",   "sequence_editor.preview_back",         _g(lambda t: t.sequence_editor.preview_back)),
    ],
    ("SEQUENCE_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "sequence_editor.space.header",         _g(lambda t: t.sequence_editor.space.header)),
        ("ヘッダーテキスト", "sequence_editor.space.header_text",    _g(lambda t: t.sequence_editor.space.header_text)),
    ],
    # -- グラフエディター/ドライバー --
    ("GRAPH_EDITOR", "WINDOW"): [
        ("背景",             "graph_editor.space.back",              _g(lambda t: t.graph_editor.space.back)),
        ("グリッド",         "graph_editor.grid",                    _g(lambda t: t.graph_editor.grid)),
        ("頂点",             "graph_editor.vertex",                  _g(lambda t: t.graph_editor.vertex)),
        ("頂点選択",         "graph_editor.vertex_select",           _g(lambda t: t.graph_editor.vertex_select)),
        ("ハンドル(フリー)", "graph_editor.handle_free",             _g(lambda t: t.graph_editor.handle_free)),
        ("ハンドル(自動)",   "graph_editor.handle_auto",             _g(lambda t: t.graph_editor.handle_auto)),
    ],
    ("GRAPH_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "graph_editor.space.header",            _g(lambda t: t.graph_editor.space.header)),
        ("ヘッダーテキスト", "graph_editor.space.header_text",       _g(lambda t: t.graph_editor.space.header_text)),
    ],
    # -- ノンリニアアニメーション --
    ("NLA_EDITOR", "WINDOW"): [
        ("背景",             "nla_editor.space.back",                _g(lambda t: t.nla_editor.space.back)),
        ("ストリップ",       "nla_editor.strip",                     _g(lambda t: t.nla_editor.strip)),
        ("ストリップ選択",   "nla_editor.strip_select",              _g(lambda t: t.nla_editor.strip_select)),
    ],
    ("NLA_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "nla_editor.space.header",              _g(lambda t: t.nla_editor.space.header)),
        ("ヘッダーテキスト", "nla_editor.space.header_text",         _g(lambda t: t.nla_editor.space.header_text)),
    ],
    # -- テキストエディター --
    ("TEXT_EDITOR", "WINDOW"): [
        ("背景",             "text_editor.space.back",               _g(lambda t: t.text_editor.space.back)),
        ("組み込み構文",     "text_editor.syntax_builtin",           _g(lambda t: t.text_editor.syntax_builtin)),
        ("文字列構文",       "text_editor.syntax_string",            _g(lambda t: t.text_editor.syntax_string)),
        ("コメント構文",     "text_editor.syntax_comment",           _g(lambda t: t.text_editor.syntax_comment)),
        ("カーソル",         "text_editor.cursor",                   _g(lambda t: t.text_editor.cursor)),
        ("行番号",           "text_editor.line_numbers",             _g(lambda t: t.text_editor.line_numbers)),
    ],
    ("TEXT_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "text_editor.space.header",             _g(lambda t: t.text_editor.space.header)),
        ("ヘッダーテキスト", "text_editor.space.header_text",        _g(lambda t: t.text_editor.space.header_text)),
    ],
    # -- ファイル/アセットブラウザー --
    ("FILE_BROWSER", "WINDOW"): [
        ("背景",             "file_browser.space.back",              _g(lambda t: t.file_browser.space.back)),
        ("選択ハイライト",   "file_browser.selected_highlight",      _g(lambda t: t.file_browser.selected_highlight)),
    ],
    ("FILE_BROWSER", "HEADER"): [
        ("ヘッダー背景",     "file_browser.space.header",            _g(lambda t: t.file_browser.space.header)),
        ("ヘッダーテキスト", "file_browser.space.header_text",       _g(lambda t: t.file_browser.space.header_text)),
    ],
    # -- プリファレンス --
    ("PREFERENCES", "WINDOW"): [
        ("背景",             "preferences.space.back",               _g(lambda t: t.preferences.space.back)),
        ("パネル背景",       "preferences.space.panelcolors.back",   _g(lambda t: t.preferences.space.panelcolors.back)),
        ("パネルヘッダー",   "preferences.space.panelcolors.header", _g(lambda t: t.preferences.space.panelcolors.header)),
    ],
    ("PREFERENCES", "HEADER"): [
        ("ヘッダー背景",     "preferences.space.header",             _g(lambda t: t.preferences.space.header)),
        ("ヘッダーテキスト", "preferences.space.header_text",        _g(lambda t: t.preferences.space.header_text)),
    ],
    # -- 情報 --
    ("INFO", "WINDOW"): [
        ("背景",             "info.space.back",                      _g(lambda t: t.info.space.back)),
        ("エラー背景",       "info.info_error",                      _g(lambda t: t.info.info_error)),
        ("警告背景",         "info.info_warning",                    _g(lambda t: t.info.info_warning)),
        ("情報背景",         "info.info_info",                       _g(lambda t: t.info.info_info)),
    ],
    ("INFO", "HEADER"): [
        ("ヘッダー背景",     "info.space.header",                    _g(lambda t: t.info.space.header)),
        ("ヘッダーテキスト", "info.space.header_text",               _g(lambda t: t.info.space.header_text)),
    ],
    # -- スプレッドシート --
    ("SPREADSHEET", "WINDOW"): [
        ("背景",             "spreadsheet.space.back",               _g(lambda t: t.spreadsheet.space.back)),
        ("行(交互)",         "spreadsheet.row_alternate",            _g(lambda t: t.spreadsheet.row_alternate)),
    ],
    ("SPREADSHEET", "HEADER"): [
        ("ヘッダー背景",     "spreadsheet.space.header",             _g(lambda t: t.spreadsheet.space.header)),
        ("ヘッダーテキスト", "spreadsheet.space.header_text",        _g(lambda t: t.spreadsheet.space.header_text)),
    ],
    # -- 動画クリップエディター --
    ("CLIP_EDITOR", "WINDOW"): [
        ("背景",             "clip_editor.space.back",               _g(lambda t: t.clip_editor.space.back)),
    ],
    ("CLIP_EDITOR", "HEADER"): [
        ("ヘッダー背景",     "clip_editor.space.header",             _g(lambda t: t.clip_editor.space.header)),
        ("ヘッダーテキスト", "clip_editor.space.header_text",        _g(lambda t: t.clip_editor.space.header_text)),
    ],
}

AREA_NAMES = {
    "VIEW_3D":          "3Dビューポート",
    "PROPERTIES":       "プロパティ",
    "OUTLINER":         "アウトライナー",
    "NODE_EDITOR":      "ノードエディター",
    "IMAGE_EDITOR":     "画像/UVエディター",
    "DOPESHEET_EDITOR": "ドープシート/タイムライン",
    "SEQUENCE_EDITOR":  "ビデオシーケンサー",
    "GRAPH_EDITOR":     "グラフエディター/ドライバー",
    "NLA_EDITOR":       "ノンリニアアニメーション",
    "TEXT_EDITOR":      "テキストエディター",
    "FILE_BROWSER":     "ファイル/アセットブラウザー",
    "PREFERENCES":      "プリファレンス",
    "INFO":             "情報",
    "SPREADSHEET":      "スプレッドシート",
    "CLIP_EDITOR":      "動画クリップエディター",
    "TOPBAR":           "トップバー",
    "STATUSBAR":        "ステータスバー",
    "CONSOLE":          "Pythonコンソール",
    "EMPTY":            "---",
}

REGION_NAMES = {
    "WINDOW":         "メイン",
    "HEADER":         "ヘッダー",
    "UI":             "Nパネル",
    "TOOLS":          "Tパネル",
    "FOOTER":         "フッター",
    "TOOL_HEADER":    "ツールヘッダー",
    "NAVIGATION_BAR": "ナビゲーションバー",
    "TEMPORARY":      "ポップアップ",
    "HUD":            "HUD",
}


# =============================================================
# GPU 描画ユーティリティ
# =============================================================

_shader_cache = None

def _shader():
    global _shader_cache
    if _shader_cache is None:
        _shader_cache = gpu.shader.from_builtin("UNIFORM_COLOR")
    return _shader_cache


def draw_quad(x, y, w, h, color):
    sh = _shader()
    verts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    batch = batch_for_shader(sh, "TRIS",
                             {"pos": verts},
                             indices=[(0, 1, 2), (0, 2, 3)])
    sh.uniform_float("color", color)
    batch.draw(sh)


def draw_text(x, y, text, size, color, font_id=0):
    blf.position(font_id, x, y, 0)
    blf.size(font_id, size)
    blf.color(font_id, *color)
    blf.draw(font_id, text)


def text_w(text, size, font_id=0):
    blf.size(font_id, size)
    return blf.dimensions(font_id, text)[0]


def col_hex(col):
    if col is None:
        return "N/A"
    r = max(0.0, min(1.0, col[0]))
    g = max(0.0, min(1.0, col[1]))
    b = max(0.0, min(1.0, col[2]))
    return "#{:02X}{:02X}{:02X}".format(int(r * 255), int(g * 255), int(b * 255))


# =============================================================
# ツールチップ描画コールバック
# =============================================================

# レイアウト定数
_PAD      = 12
_ROW_H    = 44
_SW_SZ    = 14
_TT_W     = 390
_HDR_H    = 34
_SZ_TITLE = 12
_SZ_LABEL = 12
_SZ_PATH  = 10
_SZ_HEX   = 11

# カラーパレット (RGBA float)
_C_BG     = (0.07, 0.07, 0.07, 0.93)
_C_HDR    = (0.12, 0.12, 0.12, 1.00)
_C_BORDER = (0.85, 0.49, 0.05, 1.00)
_C_DIV    = (0.20, 0.20, 0.20, 1.00)
_C_WHITE  = (0.95, 0.95, 0.95, 1.00)
_C_GRAY   = (0.55, 0.55, 0.55, 1.00)
_C_BLUE   = (0.40, 0.75, 1.00, 1.00)
_C_SW_BDR = (0.15, 0.15, 0.15, 1.00)
_C_NONE   = (0.25, 0.25, 0.25, 1.00)


def draw_inspector_tooltip():
    """
    WINDOW リージョン専用コールバック。
    マウスがヘッダー・アイコン等の小さいリージョンにあるときも、
    広い WINDOW リージョン内にツールチップを描画して切れを防ぐ。
    """
    if not _st.active:
        return

    ctx = bpy.context
    if not (ctx.region and ctx.area):
        return

    region = ctx.region
    area   = ctx.area

    # WINDOW または TEMPORARY リージョンのみで描画する
    if region.type not in ("WINDOW", "TEMPORARY"):
        return

    mx, my = _st.mouse_x, _st.mouse_y

    # マウスがこのエリア全体 (ヘッダー含む) に入っているか
    if not (area.x <= mx < area.x + area.width and
            area.y <= my < area.y + area.height):
        return

    # モーダルが追跡したリージョンタイプでマッピングを引く
    entries = THEME_MAP.get((area.type, _st.region_type))
    if not entries:
        return

    theme    = ctx.preferences.themes[0]
    resolved = [(lbl, path, getter(theme)) for lbl, path, getter in entries]
    if not resolved:
        return

    # ── サイズ計算 ──────────────────────────────────────────────
    n    = len(resolved)
    tt_h = _HDR_H + n * _ROW_H + _PAD
    MRG  = 6   # 画面端マージン

    # マウス → WINDOW ローカル座標
    rx, ry = region.x, region.y
    rw, rh = region.width, region.height
    lmx = mx - rx
    lmy = my - ry

    # ── 初期位置: マウス右下 ─────────────────────────────────────
    tx = lmx + 18
    ty = lmy - tt_h - 8

    # 右端にはみ出す → 左に逃がす
    if tx + _TT_W > rw - MRG:
        tx = lmx - _TT_W - 10

    # 下端 → マウスの上に表示
    if ty < MRG:
        ty = lmy + 20

    # 上端オーバー → 上詰め
    if ty + tt_h > rh - MRG:
        ty = rh - tt_h - MRG

    # それでも下端を割る場合 → 下詰め
    if ty < MRG:
        ty = MRG

    # 左端クランプ
    if tx < MRG:
        tx = MRG

    # 右端クランプ
    if tx + _TT_W > rw - MRG:
        tx = rw - _TT_W - MRG
    if tx < MRG:
        tx = MRG

    # ── GPU描画 ─────────────────────────────────────────────────
    gpu.state.blend_set("ALPHA")

    draw_quad(tx, ty, _TT_W, tt_h, _C_BG)
    draw_quad(tx, ty + tt_h - _HDR_H, _TT_W, _HDR_H, _C_HDR)
    draw_quad(tx - 1,         ty - 1,        _TT_W + 2, 2,       _C_BORDER)
    draw_quad(tx - 1,         ty + tt_h - 1, _TT_W + 2, 2,       _C_BORDER)
    draw_quad(tx - 1,         ty - 1,        2,         tt_h + 2, _C_BORDER)
    draw_quad(tx + _TT_W - 1, ty - 1,        2,         tt_h + 2, _C_BORDER)
    draw_quad(tx, ty + tt_h - _HDR_H, _TT_W, 1, _C_BORDER)

    # ヘッダーテキスト (エリア名 > ホバー中リージョン名)
    a_name = AREA_NAMES.get(area.type, area.type)
    r_name = REGION_NAMES.get(_st.region_type, _st.region_type or "---")
    t_y    = ty + tt_h - _HDR_H + (_HDR_H - _SZ_TITLE) // 2 - 1
    draw_text(tx + _PAD, t_y, "{0}  >  {1}".format(a_name, r_name), _SZ_TITLE, _C_WHITE)

    cur_y = ty + tt_h - _HDR_H - 1

    for i, (label, path, col) in enumerate(resolved):
        cur_y -= _ROW_H

        if i > 0:
            draw_quad(tx + _PAD, cur_y + _ROW_H, _TT_W - _PAD * 2, 1, _C_DIV)

        mid_y = cur_y + _ROW_H // 2

        sx = tx + _PAD
        sy = mid_y - _SW_SZ // 2
        draw_quad(sx - 1, sy - 1, _SW_SZ + 2, _SW_SZ + 2, _C_SW_BDR)
        if col is not None:
            sw_col = (max(0.0, min(1.0, col[0])),
                      max(0.0, min(1.0, col[1])),
                      max(0.0, min(1.0, col[2])),
                      1.0)
            draw_quad(sx, sy, _SW_SZ, _SW_SZ, sw_col)
        else:
            draw_quad(sx, sy, _SW_SZ, _SW_SZ, _C_NONE)

        text_x = sx + _SW_SZ + 8
        draw_text(text_x, mid_y + 3, label, _SZ_LABEL, _C_WHITE)
        draw_text(text_x, mid_y - _SZ_PATH - 3,
                  "themes[0].{0}".format(path), _SZ_PATH, _C_BLUE)

        hex_str = col_hex(col)
        hx = tx + _TT_W - _PAD - text_w(hex_str, _SZ_HEX) - 4
        draw_text(hx, mid_y - _SZ_HEX // 2, hex_str, _SZ_HEX, _C_GRAY)

    gpu.state.blend_set("NONE")


# =============================================================
# ドローハンドラ 追加 / 削除
# =============================================================

_SPACE_TYPE_NAMES = [
    "SpaceView3D", "SpaceProperties", "SpaceOutliner", "SpaceNodeEditor",
    "SpaceImageEditor", "SpaceSequenceEditor", "SpaceDopeSheetEditor",
    "SpaceNLA", "SpaceGraphEditor", "SpaceTextEditor", "SpaceFileBrowser",
    "SpaceInfo", "SpacePreferences", "SpaceSpreadsheet", "SpaceClipEditor",
]

# WINDOW のみ: 広いリージョンで描画することでクリッピングを防ぐ
# TEMPORARY: ポップアップメニュー (右クリック・Shift+A) 対応
_REGION_TYPES = ["WINDOW", "TEMPORARY"]


def _add_handlers():
    for type_name in _SPACE_TYPE_NAMES:
        SpaceType = getattr(bpy.types, type_name, None)
        if SpaceType is None:
            continue
        for rtype in _REGION_TYPES:
            try:
                h = SpaceType.draw_handler_add(
                    draw_inspector_tooltip, (), rtype, "POST_PIXEL"
                )
                _st.draw_handles["{0}_{1}".format(type_name, rtype)] = (SpaceType, rtype, h)
            except Exception:
                pass


def _remove_handlers():
    for _key, (SpaceType, rtype, h) in list(_st.draw_handles.items()):
        try:
            SpaceType.draw_handler_remove(h, rtype)
        except Exception:
            pass
    _st.draw_handles.clear()


def _redraw_all(context):
    if context.screen:
        for area in context.screen.areas:
            area.tag_redraw()


# =============================================================
# モーダルオペレーター (トグル兼マウストラッカー)
# =============================================================

class THEME_OT_Inspector(bpy.types.Operator):
    """テーマインスペクター: 起動中はマウス位置を追跡してツールチップを表示"""
    bl_idname  = "theme.inspector"
    bl_label   = "Theme Inspector"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if _st.active:
            _st.active = False
            _remove_handlers()
            _redraw_all(context)
            return {"FINISHED"}

        _st.active      = True
        _st.mouse_x     = event.mouse_x
        _st.mouse_y     = event.mouse_y
        _st.area_type   = ""
        _st.region_type = ""
        _add_handlers()
        context.window_manager.modal_handler_add(self)
        _redraw_all(context)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if not _st.active:
            return {"CANCELLED"}

        if event.type == "MOUSEMOVE":
            _st.mouse_x = event.mouse_x
            _st.mouse_y = event.mouse_y

            if context.screen:
                for area in context.screen.areas:
                    if (area.x <= event.mouse_x < area.x + area.width and
                            area.y <= event.mouse_y < area.y + area.height):
                        _st.area_type = area.type
                        for region in area.regions:
                            if (region.x <= event.mouse_x < region.x + region.width and
                                    region.y <= event.mouse_y < region.y + region.height):
                                _st.region_type = region.type
                        break

                for area in context.screen.areas:
                    area.tag_redraw()

        return {"PASS_THROUGH"}

    def cancel(self, context):
        if _st.active:
            _st.active = False
            _remove_handlers()
            _redraw_all(context)


# =============================================================
# N-パネル
# =============================================================

class VIEW3D_PT_ThemeInspector(bpy.types.Panel):
    bl_label       = "Theme Inspector"
    bl_space_type  = "VIEW_3D"
    bl_region_type = "UI"
    bl_category    = "テーマ"

    def draw(self, context):
        layout = self.layout

        if _st.active:
            row = layout.row()
            row.alert = True
            row.operator("theme.inspector",
                         text="  インスペクター停止",
                         icon="CANCEL")

            layout.separator(factor=0.6)
            box = layout.box()
            col = box.column(align=True)
            col.label(text="ホバー中:", icon="RESTRICT_SELECT_OFF")
            col.separator(factor=0.3)
            a = AREA_NAMES.get(_st.area_type, _st.area_type or "---")
            r = REGION_NAMES.get(_st.region_type, _st.region_type or "---")
            col.label(text="  " + a)
            col.label(text="  > " + r, icon="BLANK1")

            layout.separator(factor=0.6)
            layout.label(text="ESC で停止できます", icon="INFO")

        else:
            layout.operator("theme.inspector",
                            text="  インスペクター起動",
                            icon="EYEDROPPER")

            layout.separator(factor=0.5)
            col = layout.column(align=True)
            col.scale_y = 0.85
            col.label(text="使い方:", icon="INFO")
            col.label(text="起動後、各エリアに")
            col.label(text="マウスを重ねると")
            col.label(text="対応するテーマパスが")
            col.label(text="ツールチップで表示されます")


# =============================================================
# 登録 / 解除
# =============================================================

_CLASSES = (
    THEME_OT_Inspector,
    VIEW3D_PT_ThemeInspector,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    if _st.active:
        _st.active = False
        _remove_handlers()
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
