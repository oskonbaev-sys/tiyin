"""Свои категории расходов и доходов с иконкой.
Хранятся в users.settings["ucats"] = {"expense": [[имя, иконка], ...], "income": [...]}.
Сервер: POST/DELETE /api/categories, /api/state отдаёт их, PATCH/лимиты принимают.
Бот: кнопка «Категория» показывает и свои категории (CatCb.idx 2000+ расход, 3000+ доход), карточка — со своей иконкой.
Мини-приложение: «＋ Своя категория» в выборе категории, выбор иконки, блок «Мои категории» в настройках."""
import re, sys
from pathlib import Path
R = Path("/opt/tiyin/tiyin-bot") if len(sys.argv) < 2 else Path(sys.argv[1])
P = {k: R / v for k, v in dict(svc="tiyin/service.py", srv="tiyin/server.py", vw="tiyin/views.py",
                                bt="tiyin/bot.py", web="webapp/index.html").items()}
T = {k: p.read_text() for k, p in P.items()}
assert "def user_cats" not in T["svc"], "уже применено"


def sub1(key, pat, repl, name):
    s2, n = re.subn(pat, repl, T[key], count=1, flags=re.M)
    assert n == 1, "не найдено: " + name
    T[key] = s2


# ---------- service.py ----------
T["svc"] = T["svc"].rstrip("\n") + '''


def user_cats(user) -> dict:
    """Свои категории пользователя: {"expense": [[имя, иконка]], "income": [...]}."""
    import json as _json
    try:
        u = _json.loads(user["settings"] or "{}").get("ucats") or {}
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        u = {}
    return {k: [[str(x[0]), str(x[1])] for x in (u.get(k) or []) if isinstance(x, list) and len(x) == 2]
            for k in ("expense", "income")}


def user_cat_names(user, kind) -> list:
    return [x[0] for x in user_cats(user)[kind]]
'''

# ---------- server.py ----------
sub1("srv", r'"categories": ALL_CATEGORIES, "income_categories": INCOME_CATEGORIES,',
     lambda m: '"categories": ALL_CATEGORIES + service.user_cat_names(user, "expense"), '
               '"income_categories": INCOME_CATEGORIES + service.user_cat_names(user, "income"), '
               '"custom_categories": service.user_cats(user),', "state")
sub1("srv", r'if cat not in ALL_CATEGORIES and not \(kind == "income" and cat in INCOME_CATEGORIES\):',
     lambda m: 'if cat not in ALL_CATEGORIES + service.user_cat_names(user, "expense") and not (kind == "income" and cat in INCOME_CATEGORIES + service.user_cat_names(user, "income")):',
     "patch validation")
sub1("srv", r'if cat and cat not in ALL_CATEGORIES:\n',
     lambda m: 'if cat and cat not in ALL_CATEGORIES + service.user_cat_names(user, "expense"):\n', "limit validation")
sub1("srv", r'^(\s*)if method == "POST" and path == "/api/settings":\n',
     lambda m: f'{m.group(1)}if path == "/api/categories":\n{m.group(1)}    return self._categories(method, db, user, uid, qs)\n' + m.group(0),
     "categories route")
sub1("srv", r'^(\s*)def _big_body\(self', lambda m: (lambda i: f'''{i}def _categories(self, method, db, user, uid, qs):
{i}    from .parser import ALL_CATEGORIES as _AC, INCOME_CATEGORIES as _IC
{i}    u = service.user_cats(user)
{i}    if method == "POST":
{i}        b = self._body()
{i}        kind = "income" if b.get("kind") == "income" else "expense"
{i}        name = re.sub(r"\\s+", " ", str(b.get("name") or "")).strip()[:30]
{i}        icon = str(b.get("icon") or "").strip()[:8] or "🧾"
{i}        if not name:
{i}            raise ApiError(422, "Введите название")
{i}        base = list(_IC) if kind == "income" else list(_AC)
{i}        if name.lower() in [c.lower() for c in base + [x[0] for x in u[kind]]]:
{i}            raise ApiError(422, "Такая категория уже есть")
{i}        if len(u[kind]) >= 40:
{i}            raise ApiError(422, "Слишком много своих категорий")
{i}        u[kind].append([name, icon])
{i}    elif method == "DELETE":
{i}        kind = "income" if (qs.get("kind") or [""])[0] == "income" else "expense"
{i}        name = (qs.get("name") or [""])[0]
{i}        u[kind] = [x for x in u[kind] if x[0] != name]
{i}    else:
{i}        raise ApiError(405, "method not allowed")
{i}    try:
{i}        s = json.loads(user["settings"] or "{{}}")
{i}    except ValueError:
{i}        s = {{}}
{i}    s["ucats"] = u
{i}    db.x("UPDATE users SET settings=? WHERE tg_id=?", (json.dumps(s, ensure_ascii=False), uid))
{i}    return self._json(200, {{"ok": True, "custom_categories": u}})

''')(m.group(1)) + m.group(0), "methods")

# ---------- views.py ----------
sub1("vw", r'^def category_markup\(tx_id: int, income: bool = False\) -> InlineKeyboardMarkup:\n(\s*)if income:\n(\s*)rows = _rows\(\(InlineKeyboardButton\(text=f"\{INC_EMOJI\.get\(c, \'🧾\'\)\} \{c\}",\n'
     r'\s*callback_data=CatCb\(id=tx_id, idx=INC_BASE \+ i\)\.pack\(\)\)\n\s*for i, c in enumerate\(INCOME_CATEGORIES\)\), 2\)\n',
     lambda m: ('def category_markup(tx_id: int, income: bool = False, extra=()) -> InlineKeyboardMarkup:\n'
                f'{m.group(1)}ext = [InlineKeyboardButton(text=f"{{ic}} {{n}}", callback_data=CatCb(id=tx_id, idx=(3000 if income else 2000) + i).pack())\n'
                f'{m.group(1)}       for i, (n, ic) in enumerate(extra)]\n'
                f'{m.group(1)}if income:\n'
                f'{m.group(2)}rows = _rows([*(InlineKeyboardButton(text=f"{{INC_EMOJI.get(c, \'🧾\')}} {{c}}",\n'
                f'{m.group(2)}             callback_data=CatCb(id=tx_id, idx=INC_BASE + i).pack())\n'
                f'{m.group(2)}             for i, c in enumerate(INCOME_CATEGORIES)), *ext], 2)\n'), "category_markup income")
sub1("vw", r'^(\s*)rows = _rows\(\(InlineKeyboardButton\(text=f"\{EMOJI\.get\(c, \'🧾\'\)\} \{c\}",\n\s*callback_data=CatCb\(id=tx_id, idx=i\)\.pack\(\)\)\n\s*for i, c in enumerate\(ALL_CATEGORIES\)\), 2\)\n',
     lambda m: (f'{m.group(1)}rows = _rows([*(InlineKeyboardButton(text=f"{{EMOJI.get(c, \'🧾\')}} {{c}}",\n'
                f'{m.group(1)}             callback_data=CatCb(id=tx_id, idx=i).pack())\n'
                f'{m.group(1)}             for i, c in enumerate(ALL_CATEGORIES)), *ext], 2)\n'), "category_markup expense")
sub1("vw", r"return \(f\"\{EMOJI\.get\(tx\['category'\], '🧾'\)\} <b>",
     lambda m: "_ic = EMOJI.get(tx['category']) or INC_EMOJI.get(tx['category']) or dict(service.user_cats(user)[\"income\" if tx[\"kind\"] == \"income\" else \"expense\"]).get(tx['category'], '🧾')\n"
               "    return (f\"{_ic} <b>", "card icon")

# ---------- bot.py ----------
sub1("bt", r'reply_markup=views\.category_markup\(tx\["id"\], tx\["kind"\] == "income"\)\)',
     lambda m: 'reply_markup=views.category_markup(tx["id"], tx["kind"] == "income", service.user_cats(user)["income" if tx["kind"] == "income" else "expense"]))',
     "ed call")
sub1("bt", r'^(\s*)income = callback_data\.idx >= views\.INC_BASE\n\s*i = callback_data\.idx - views\.INC_BASE if income else callback_data\.idx\n\s*cats = INCOME_CATEGORIES if income else ALL_CATEGORIES\n',
     lambda m: (lambda i: f'{i}_u, _x = service.user_cats(user), callback_data.idx\n'
                          f'{i}if _x >= 3000:\n{i}    income, i, cats = True, _x - 3000, [c[0] for c in _u["income"]]\n'
                          f'{i}elif _x >= 2000:\n{i}    income, i, cats = False, _x - 2000, [c[0] for c in _u["expense"]]\n'
                          f'{i}elif _x >= views.INC_BASE:\n{i}    income, i, cats = True, _x - views.INC_BASE, INCOME_CATEGORIES\n'
                          f'{i}else:\n{i}    income, i, cats = False, _x, ALL_CATEGORIES\n')(m.group(1)), "cb_category")

# ---------- webapp ----------
sub1("web", r'^(async function load\(\) \{ S = await jget\(.*\); )render\(\); \}',
     lambda m: m.group(1) + 'applyCustom(); render(); }', "load")
sub1("web", r'homeSheet\("expense", c\); \}\}\)\)\)\)\);',
     lambda m: 'homeSheet("expense", c); }})), addCatChip(() => ov, "expense"))));', "expense chip")
sub1("web", r'homeSheet\("income", name\); \}\}\)\)\)\)\);',
     lambda m: 'homeSheet("income", name); }})), addCatChip(() => ov, "income"))));', "income chip")
sub1("web", r'^(\s*)if \(tab === "settings"\) i18nSettingsBlock\(app\);\n',
     lambda m: m.group(0) + f'{m.group(1)}if (tab === "settings") customCatsBlock(app);\n', "settings block")
sub1("web", r'^function expenseSheet\(\) \{\n', lambda m: r'''const UC_ICONS = ["🛒","🍔","☕","🍕","🥩","🍎","🍰","🚕","🚌","🚗","⛽","🅿️","🔧","🏠","💡","🧹","📱","💻","📺","🎮","🎬","🎵","📚","🎓","💊","🏥","🦷","🏋️","⚽","🥋","👕","👟","💄","💇","🎁","👶","🐶","✈️","🏨","🕌","🤲","❤️","💸","💳","🏦","📈","💼","🛠","🚚","🎉","🚬","🧾"];
function applyCustom() {
  if (window._incN === undefined) window._incN = INCOME_CATS.length;
  INCOME_CATS.splice(window._incN);
  const u = (S && S.custom_categories) || {};
  for (const [n, i] of (u.expense || [])) EMOJI[n] = i;
  for (const [n, i] of (u.income || [])) { EMOJI[n] = i; INCOME_CATS.push([n, i]); }
}
function addCatChip(getOv, kind) {
  return el("button", {class: "chip", style: "border:1px dashed currentColor;opacity:.8", text: "＋ Своя категория", onclick: () => { getOv().remove(); catEditor(kind, true); }});
}
function catEditor(kind, reopen) {
  let icon = UC_ICONS[0];
  const prev = el("div", {style: "font-size:44px;text-align:center;margin:4px 0 8px", text: icon});
  const name = el("input", {placeholder: "Название", maxlength: "30", enterkeyhint: "done"});
  const own = el("input", {placeholder: "Или свой эмодзи", maxlength: "8", style: "margin-top:8px"});
  own.addEventListener("input", () => { const v = own.value.trim(); if (v) { icon = v; prev.textContent = v; } });
  const grid = el("div", {class: "chips", style: "max-height:30vh;overflow:auto;margin-top:8px"},
    ...UC_ICONS.map(ic => el("button", {class: "chip", style: "font-size:22px;padding:6px 10px", text: ic, onclick: () => { icon = ic; prev.textContent = ic; own.value = ""; }})));
  const close = () => ov.remove();
  const save = el("button", {class: "hm-save", text: "Добавить", onclick: () => act(async () => {
    const n = name.value.trim();
    if (!n) throw new Error("Введите название");
    await api("/api/categories", "POST", {kind, name: n, icon});
    close(); toast("Категория добавлена");
    await load();
    if (reopen) (kind === "income" ? incomeSheet : expenseSheet)();
  })});
  const ov = el("div", {class: "sheet", onclick: e => { if (e.target === ov) close(); }},
    el("div", {},
      el("div", {class: "hm-title"}, el("span", {text: kind === "income" ? "Новая категория дохода" : "Новая категория расхода"}),
        el("button", {class: "ghost", text: "×", "aria-label": "Закрыть", onclick: close})),
      prev, name, grid, own, el("div", {style: "height:10px"}), save));
  document.body.append(ov);
  setTimeout(() => name.focus(), 50);
}
function customCatsBlock(app) {
  const u = S.custom_categories || {};
  const items = [...(u.expense || []).map(x => ["expense", x]), ...(u.income || []).map(x => ["income", x])];
  const row = ([k, [n, i]]) => el("div", {style: "display:flex;align-items:center;gap:10px;padding:8px 0"},
    el("span", {style: "font-size:22px", text: i}), el("span", {style: "flex:1", text: n}),
    el("span", {class: "muted", text: k === "income" ? "доход" : "расход"}),
    el("button", {class: "ghost", text: "✕", "aria-label": "Удалить", onclick: () => act(async () => {
      await api("/api/categories?kind=" + k + "&name=" + encodeURIComponent(n), "DELETE"); toast("Удалено"); await load(); })}));
  app.append(el("h2", {text: "Мои категории"}), el("div", {class: "card"},
    ...(items.length ? items.map(row) : [el("div", {class: "muted", text: "Своих категорий пока нет."})]),
    el("div", {style: "display:flex;gap:8px;margin-top:10px"},
      el("button", {style: "flex:1", text: "＋ Расход", onclick: () => catEditor("expense", false)}),
      el("button", {style: "flex:1", text: "＋ Доход", onclick: () => catEditor("income", false)}))));
}
''' + m.group(0), "js functions")

for k, p in P.items():
    p.write_text(T[k])
print("PATCH OK")
