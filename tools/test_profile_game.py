"""Игра «Delivery Run» внизу профиля клиентского приложения — пока только у владельца.

Владелец, 20 дек 2026: «сделай так чтобы я в своем профиле клиентского бота ambar мог играть
в мини игру, внизу самой нижней кнопкой ее сделай / это та которая с динозавриком / ну типо
курьер прыгает». Игра уже жила в листе подтверждённого заказа; кнопка в профиле открывает её же.

1. Сервер: настоящая ручка /api/me — «game» только аккаунтам из config.GAME_IDS (строки
   AMBAR_GAME_IDS нет — тест-заказчики, то есть владелец; «*» — всем) и тем, кому включена
   «Эмуляция» (он же, позже в тот же день: «аккаунту владельца у которого стоит эмуляция
   оплаты криптой тоже»).
2. Страница: кнопка самая нижняя в профиле и спрятана, пока сервер её не открыл.
3. Игра: настоящий её код в node на остановленных часах. Прыжок, столкновение, заново; после
   выхода не остаётся ни таймера, ни кадра, ни звука; кнопка телеграма — только на время игры,
   открытой из профиля.

    python3 tools/test_profile_game.py
"""
import asyncio, importlib, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN",
           "AMBAR_GAME_IDS", "AMBAR_FOUNDER_ID"):
    os.environ[_k] = ""                       # до импорта кода проекта: ни базы, ни телеграма
os.environ["AMBAR_OWNER_IDS"] = "77"          # STAR открывают с другого аккаунта, чем клиентское приложение
os.environ["AMBAR_TEST_ORDER_IDS"] = "1,77"
import logging; logging.disable(logging.CRITICAL)
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import config, db, api_server                                         # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "index-6.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


async def видит(uid):
    api_server.validate_init_data = lambda s: {"id": uid, "first_name": "Т"}
    r = make_mocked_request("GET", "/api/me", headers={"Authorization": "tma x"})
    return json.loads((await api_server.handle_me(r)).text).get("game")


def списки(строка):
    os.environ["AMBAR_GAME_IDS"] = строка
    c = importlib.reload(config)
    api_server._GAME_ALL, api_server._GAME_IDS = c.GAME_ALL, c.GAME_IDS


async def сервер():
    print("— сервер: кому открыта кнопка")
    db._db = AsyncMongoMockClient()["profile_game"]
    eq("владелец", await видит(1), True)
    eq("обычный клиент", await видит(2), False)
    for uid in (3, 4):
        await db._db.users.insert_one({"telegram_id": uid, "name": "Т"})
    await db.set_crypto_emu_allowed(3, True)
    eq("аккаунт с «Эмуляцией» — да, соседний без неё — нет", [await видит(3), await видит(4)], [True, False])
    списки("5")
    eq("свой список в .env: он и решает, «Эмуляция» — сверх него", [await видит(5), await видит(1), await видит(3)], [True, False, True])
    списки("*")
    eq("«*» — всем", [await видит(1), await видит(2)], [True, True])
    списки("")
    await db.set_crypto_emu_allowed(3, False)
    eq("«Эмуляцию» выключили — кнопки нет", await видит(3), False)

asyncio.run(сервер())

print("— страница: низ профиля")
S = open(PAGE, encoding="utf-8").read()
профиль = S[S.index('<div id="pg-profile"'):S.index("<!-- ═══ BOSS EASTER EGG")]
eq("последняя кнопка профиля", re.findall(r'onclick="([^"]*)"', профиль)[-1], "openProfileGame()")
секция = re.search(r'<div class="prof-hub-section" id="hub-game"[^>]*>', профиль).group(0)
eq("спрятана, пока сервер не открыл", секция.endswith(" hidden>"), True)
eq("открывает её только флаг сервера", re.findall(r"_hg\.hidden\s*=\s*([^;]+);", S), ["!d.game"])
eq("подпись", "set('phub-t-game',ru?'Игра':'Game');" in S, True)

print("— игра: настоящий код на остановленных часах")
код = S[S.index("const _G={state:'idle'"):S.index("function _initAodSwipe(){")]
JS = r"""
'use strict';
let ids=0,сейчас=0;const таймеры=new Map(),кадры=new Map(),звуки=[],журнал=[],назад=new Set();
global.setTimeout=(f,ms)=>{таймеры.set(++ids,{f,at:сейчас+ms});return ids};global.clearTimeout=i=>{таймеры.delete(i)};
global.requestAnimationFrame=f=>{кадры.set(++ids,f);return ids};global.cancelAnimationFrame=i=>{кадры.delete(i)};
Date.now=()=>сейчас;
const время=мс=>{сейчас+=мс;for(const [i,t] of [...таймеры])if(t.at<=сейчас){таймеры.delete(i);t.f()}};
const кадр=(n=1)=>{while(n--){const f=[...кадры.values()];кадры.clear();f.forEach(x=>x())}};
class CL{constructor(){this.s=new Set()}add(...c){c.forEach(x=>this.s.add(x))}remove(...c){c.forEach(x=>this.s.delete(x))}contains(c){return this.s.has(c)}toggle(c,v){v?this.s.add(c):this.s.delete(c)}}
const ctx=new Proxy({},{get:(t,k)=>k in t?t[k]:()=>({addColorStop(){}}),set:(t,k,v)=>{t[k]=v;return true}});
const els={};const el=id=>els[id]||(els[id]={textContent:'',style:{},classList:new CL(),offsetWidth:390,offsetHeight:844,getContext:()=>ctx});
global.Audio=class{constructor(s){this.имя=s.split('/').pop();this.paused=true;звуки.push(this)}play(){this.paused=false;return Promise.resolve()}pause(){this.paused=true}};
const картинки=[];global.Image=class{set src(v){картинки.push(this)}};
global.localStorage={d:{},getItem(k){return this.d[k]??null},setItem(k,v){this.d[k]=String(v)}};global.window={devicePixelRatio:2};
const lang='ru',haptic={light(){},error(){}},closeAod=()=>{};
const tg={BackButton:{show(){журнал.push('есть')},hide(){журнал.push('нет')},onClick(f){назад.add(f)},offClick(f){назад.delete(f)}}};
/*КОД*/
const осталось=()=>({таймеров:таймеры.size,кадров:кадры.size,звук:звуки.filter(a=>!a.paused).map(a=>a.имя)});
const палец=()=>el('game-canvas').ontouchstart({preventDefault(){}});
const видна=()=>el('game-ov').classList.contains('is-open'),O={};
_preloadGameAssets();
openProfileGame();время(50);время(50);O.ждёт=осталось();closeGame();O.вышлиПриЗагрузке=[осталось(),видна()];время(5000);кадр();
openProfileGame();время(50);время(1950);кадр();O.неДождалась=[_G.state,el('game-start-screen').style.display];closeGame();
картинки.forEach(i=>i.onload());openProfileGame();closeGame();O.открылИВышел=осталось();
журнал.length=0;openProfileGame();кадр();O.открыта=[видна(),журнал.slice(),назад.size,el('game-ov').classList.contains('from-prof')];
палец();кадр(5);O.едет=[_G.state,_G.player.y===_G.gY];палец();кадр(5);O.прыжок=_G.player.y<_G.gY-40;_G.nextObs=9999;кадр(60);O.сел=_G.player.y===_G.gY;
_G.nextObs=0;for(let i=0;i<400&&_G.state==='playing';i++)кадр();O.столкнулся=[_G.state,el('game-over-screen').classList.contains('is-open'),осталось()];
const назадТГ=[...назад][0];startGame();O.заново=[_G.state,_G.score,el('game-over-screen').classList.contains('is-open'),осталось()];
назадТГ();кадр(3);время(5000);O.назадИзЗаезда=[видна(),осталось(),журнал.slice(),назад.size];
openProfileGame();кадр();палец();_G.nextObs=0;for(let i=0;i<400&&_G.state==='playing';i++)кадр();closeGame();O.назадСКонца=[видна(),осталось()];
журнал.length=0;openGame();кадр();O.изЗаказа=[видна(),журнал.includes('есть'),назад.size,el('game-ov').classList.contains('from-prof')];closeGame();O.закрыта=[видна(),осталось()];
console.log(JSON.stringify(O));
"""
r = subprocess.run(["node", "-e", JS.replace("/*КОД*/", код)], capture_output=True, text=True, timeout=60)
if r.returncode:
    print(r.stderr[-1500:]); FAIL.append("node")
O = json.loads(r.stdout or "{}")
ПУСТО = {"таймеров": 0, "кадров": 0, "звук": []}
МУЗЫКА, ПАДЕНИЕ = "new_music.mp3", "new_fail.mp3"
for имя, ключ, ждём in (
        ("ждёт картинки одним таймером", "ждёт", {**ПУСТО, "таймеров": 1}),
        ("вышли, пока грузится, — не осталось ничего", "вышлиПриЗагрузке", [ПУСТО, False]),
        ("не дождалась за две секунды — открылась без картинок", "неДождалась", ["idle", "flex"]),
        ("открыл и сразу вышел — ни кадра", "открылИВышел", ПУСТО),
        ("открыта из профиля: кнопка телеграма и стрелка", "открыта", [True, ["есть"], 1, True]),
        ("касание — поехал, по дороге", "едет", ["playing", True]),
        ("касание — прыжок", "прыжок", True),
        ("сел обратно", "сел", True),
        ("столкнулся: кадры встали, музыка стихла, звук падения", "столкнулся", ["dead", True, {**ПУСТО, "звук": [ПАДЕНИЕ]}]),
        ("заново: счёт с нуля, окно конца убрано", "заново", ["playing", 0, False, {"таймеров": 0, "кадров": 1, "звук": [МУЗЫКА, ПАДЕНИЕ]}]),
        ("«назад» телеграма из заезда — всё стоит", "назадИзЗаезда", [False, ПУСТО, ["есть", "нет"], 0]),
        ("выход сразу после столкновения — звук падения не доигрывает", "назадСКонца", [False, ПУСТО]),
        ("из заказа — как было: кнопку телеграма и стрелку не показывает", "изЗаказа", [True, False, 0, False]),
        ("и закрывается так же чисто", "закрыта", [False, ПУСТО])):
    eq(имя, O.get(ключ), ждём)

print("\n" + ("ВСЁ СОШЛОСЬ" if not FAIL else "НЕ СОШЛОСЬ: " + ", ".join(FAIL)))
sys.exit(1 if FAIL else 0)
