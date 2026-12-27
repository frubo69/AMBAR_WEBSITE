# -*- coding: utf-8 -*-
"""Поиск в каталоге клиента (index-6.html): что набрал человек — то и стоит первым.

До 27 дек 2026 русские названия брендов искались по таблице «название → номера позиций», а номера
остались от прежней нумерации: «хеннесси» показывал три просекко и ни одного Hennessy, «корона» —
Captain Morgan, «шато» — сигареты. Из 106 русских названий таблицы верно работало 31.
Теперь таблица — по словам названий (SEARCH_RU), остальное — по звучанию (srchSnd) и с опечаткой.

Что проверяется на настоящем коде страницы (блок поиска, onSearch и отбор из renderGrid):
  А  номеров позиций в коде поиска нет;
  Б  каждая позиция каталога находится по русскому названию — первой;
  В  каждая находится по собственному названию (так ищут кнопки «Популярное»);
  Г  все 200 слов прежней таблицы: впереди весь бренд, чужого перед ним нет;
  Д  категории по-русски и по-английски: вся категория, в порядке витрины, лишнего нет;
  Е  опечатки, недописанное, слитное, без лишних знаков;
  Ж  бренды, которых в каталоге нет: заведут из STAR — найдутся по-русски без правки кода;
  З  чего нет — «ничего не найдено», а не полкаталога;
  И  порядок: «бакарди» — ром, потом бризер; «хеннесси хо» — XO; «виски» — в конце Baileys;
  К  слова из описаний; поиск внутри категории и избранного; сортировка по цене;
  Л  каталог перечитали — ищем по новым названиям.
Порчи: каждая должна дать провал пунктом при целом сценарии (обрыв — не поимка).

    python3 tools/test_client_search.py [--без-порч]
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
СТРАНИЦА = os.path.join(КОРЕНЬ, "index-6.html")
КАТАЛОГ = json.load(open(os.path.join(КОРЕНЬ, "catalog.json"), encoding="utf-8"))

# Как позицию назвал бы человек по-русски. Новая позиция в каталоге репозитория — допишите сюда.
НАЗВАНИЯ = {
    "Absolut 1 ltr": "абсолют|водка абсолют", "Stolichnaya 1 ltr": "столичная", "Russian Standard 1 ltr": "русский стандарт", "Skyy Vodka 1 ltr": "скай|скай водка",
    "Smirnoff Vodka 1 ltr": "смирнов|смирнофф|водка смирнов", "Beluga 0.7 ltr": "белуга", "Grey Goose 1 ltr": "серый гусь|грей гус", "Belvedere 1 ltr": "бельведер",
    "Ciroc 1 ltr": "сирок", "Red Label 1 ltr": "ред лейбл|рэд лейбл|красная этикетка", "Black Label 1 ltr": "блэк лейбл|блек лейбл|черная этикетка|чёрная этикетка",
    "Jack Daniels 1 ltr": "джек дэниэлс|джек дэниелс|джек дениелс|джек", "Chivas Regal 12Y 1 ltr": "чивас 12|чивас ригал 12|чивас 12 лет|чивас",
    "Jameson 1 ltr": "джеймсон", "Ballantines Finest 1 ltr": "баллантайнс|балантайнс", "Double Black 1 ltr": "дабл блэк", "Gold Label 1 ltr": "голд лейбл",
    "Chivas Regal 18Y 1 ltr": "чивас 18|чивас регал 18", "Jack Daniels Honey 1 ltr": "джек дэниэлс хани|джек дэниэлс мед|джек мёд",
    "Gentleman Jack 1 ltr": "джентльмен джек", "Blue Label 1 ltr": "блю лейбл|синяя этикетка", "Chivas Royal Salute 21Y 1 ltr": "роял салют|чивас 21",
    "J&B 1 ltr": "j&b|jb|джиби|джей би", "Chivas Regal 25Y 0.7 ltr": "чивас 25", "Glenfiddich 12Y 1 ltr": "гленфиддик 12|гленфидик 12|гленфиддик",
    "Glenfiddich 15Y 1 ltr": "гленфиддик 15", "Glenfiddich 18Y 0.75 ltr": "гленфиддик 18", "Macallan 12Y 0.7 ltr": "макаллан 12|макалан 12|макаллан",
    "Macallan 15Y 0.7 ltr": "макаллан 15", "Macallan 18Y 0.75 ltr": "макаллан 18", "Heineken 0.33 can": "хайнекен банка|хайнекен",
    "Heineken 0.33 bottle": "хайнекен бутылка", "Budweiser 0.33 can": "бадвайзер банка|будвайзер|бад", "Budweiser 0.33 bottle": "бадвайзер бутылка",
    "Stella Artois 0.33 can": "стелла артуа банка|стелла|стела", "Stella Artois 0.33 bottle": "стелла артуа бутылка", "Red Horse 0.5 can": "ред хорс",
    "Amstel Light 0.33 can": "амстел|амстел лайт", "Carlsberg 0.5 can": "карлсберг", "Guinness 0.44 can": "гиннесс|гиннес|гинес", "XXL Vodka 0.25 can": "ххл|xxl",
    "Asahi Super Dry 0.33 bottle": "асахи|асахи супер драй", "Hoegaarden 0.33 bottle": "хугарден", "Corona Extra 0.355 bottle": "корона|корона экстра",
    "Peroni Nastro Azzurro 0.33 bottle": "перони", "Smirnoff Ice 0.275 bottle": "смирнофф айс|смирнов айс", "Bacardi Breezer Melon 0.275 bottle": "бакарди бризер|бризер",
    "Bacardi White 1 ltr": "бакарди белый|бакарди|бакарди уайт", "Bacardi Black 1 ltr": "бакарди чёрный|бакарди блэк", "Bacardi Gold 1 ltr": "бакарди голд",
    "Captain Morgan Black 1 ltr": "капитан морган|капитан морган блэк|капитан морган черный", "Captain Morgan Gold 1 ltr": "капитан морган голд",
    "Malibu 1 ltr": "малибу", "Martini Bianco 1 ltr": "мартини|мартини бьянко|мартини бианко", "Gordon's 1 ltr": "гордон|гордонс",
    "Bombay Sapphire 1 ltr": "бомбей|бомбей сапфир", "Hendrick's 1 ltr": "хендрикс", "Gordon Pink 0.7 ltr": "гордон пинк|розовый гордон|гордонс пинк",
    "Tanqueray 1 ltr": "танкерей", "Monkey 47 0.5 ltr": "манки 47|манки", "Malfy Con Arancia 0.7 ltr": "малфи апельсин|малфи аранча", "Malfy Rosa 0.7 ltr": "малфи роза",
    "Drumshanbo Gunpowder 0.7 ltr": "драмшанбо|ганпаудер", "Jose Cuervo Silver 1 ltr": "хосе куэрво|хосе куэрво сильвер|хосе куэрво серебро",
    "Jose Cuervo Gold 1 ltr": "хосе куэрво голд", "Patron XO Cafe 0.75 ltr": "патрон кофе|патрон хо кафе", "Patron Silver 0.75 ltr": "патрон сильвер|патрон серебро",
    "Patron Gold 0.75 ltr": "патрон голд", "Don Julio Blanco 70/75cl": "дон хулио|дон хулио бланко", "Don Julio Reposado 70/75cl": "дон хулио репосадо",
    "Don Julio Anejo 70/75cl": "дон хулио аньехо", "Don Julio 1942 70/75cl": "дон хулио 1942|1942", "Clase Azul Reposado 70/75cl": "класе азул|клас азул|класс азул",
    "Hennessy VS 1 ltr": "хеннесси|хенесси|хеннеси|хенеси|хеннесси вс|эннесси", "Hennessy VSOP 1 ltr": "хеннесси всоп|хенеси всоп", "Hennessy XO 1 ltr": "хеннесси хо",
    "Remy Martin VSOP 1 ltr": "реми мартин|реми мартен|реми", "Baileys 1 ltr": "бейлис|бейлиз|бэйлис", "Amarula 1 ltr": "амарула",
    "Jagermeister 1 ltr": "егермейстер|егерь|ягермейстер|ягер", "Aperol 1 ltr": "апероль", "Tequila Rose Strawberry Cream 0.7 ltr": "текила роуз|клубника",
    "Arak Touma 0.75 ltr": "арак тума|арак", "Efe Raki 1 ltr": "эфе раки|раки|эфе", "Moet Brut 0.75": "моэт|моет|моэт брют", "Moet Rose 0.75": "моэт розе|моет розе",
    "Moet Ice 0.75": "моэт айс", "Veuve Clicquot 0.75": "вдова клико|клико|вёв клико|вдова", "Ruinart Blanc 0.75": "руинар|руинар блан",
    "Dom Perignon 0.75": "дом периньон|периньон|дом", "Bottega Prosecco 0.75": "боттега|ботега|боттега просекко", "Bottega Rose 0.75": "боттега розе",
    "Bottega Gold 0.75": "боттега голд", "Martini Asti 0.75": "мартини асти|асти", "Zonin Prosecco 0.75": "зонин",
    "Jacob Creek Chardonnay Pinot Noir 0.75": "джейкоб крик пино нуар", "Jacob Creek Chardonnay 0.75": "джейкоб крик|джейкоб крик шардоне|джейкобс крик|шардоне",
    "Pinot Grigio Cesari 0.75": "пино гриджо|пино гриджио|чезари", "Le Grand Noir Sauvignon Blanc 0.75": "ле гранд нуар совиньон",
    "Rimapere Sauvignon Blanc 0.75": "римапере", "Calvet Sancerre 0.75": "сансер|кальвет", "Louis Moreau Chablis 0.75": "шабли",
    "Bourgogne Louis Jadot 0.75": "бургонь|луи жадо|бургундия", "Gavi Di Gavi 0.75": "гави|гави ди гави", "Oyster Bay Sauvignon Blanc 0.75": "ойстер бэй|ойстер бей",
    "Jacob Creek Shiraz 0.75": "шираз|джейкоб крик шираз", "Le Grand Noir Merlot 0.75": "мерло|ле гранд нуар мерло", "Castel Barreyres 0.75": "баррейр|кастель баррейр",
    "Chateau Perron 0.75": "шато|шато перрон|перрон", "Chateau Saint Leon 0.75": "шато сен леон|сен леон", "Campo Viejo Reserva 0.75": "кампо вьехо|кампо вьехо резерва",
    "Chateau Des Laurets 0.75": "шато де лоре|лоре", "La Celia Malbec 0.75": "мальбек|ла селия", "Campo Viejo Gran Reserva 0.75": "кампо вьехо гран резерва|гран резерва",
    "Chateau Lagrange 0.75": "шато лагранж|лагранж", "Mateus Rose 0.75": "матеус|матеуш|матеус розе", "Minuty Cotes De Provence 0.75": "минюти|минути|прованс",
    "Chateau Ksara Rose 0.75": "ксара|шато ксара", "Whispering Angel 0.75": "ангел|уисперинг эйнджел|висперинг ангел", "Saint Maur Rose 0.75": "сен мор|сент мор",
    "MiP Collection Rose 0.75": "мип", "Drostdy Hof Premier Grand Cru 5 ltr": "дростди хоф премьер|гранд крю",
    "Drostdy Hof Claret Select 5 ltr": "дростди хоф кларет|кларет", "Marlboro Gold": "мальборо|малборо|марльборо", "TEREA Sienna": "терея|терея сиена|терея сиенна",
    "TEREA Amber": "терея амбер|амбер",
}
# Слова прежней таблицы: что набирают → что обязано быть в названии (все слова сразу).
СЛОВА = """
absolut: абсолют, absolut
stolichnaya: столичная, stolichnaya
russian standard: русский стандарт, russian standard
skyy vodka: скай, skyy
smirnoff: смирнофф, смирнов, smirnoff
beluga: белуга, beluga
grey goose: серый гусь, grey goose
belvedere: бельведер, belvedere
ciroc: сирок, ciroc
red label: красная этикетка, рэд лейбл, red label
black label: чёрная этикетка, черная этикетка, блэк лейбл, black label
jack daniels: джек дэниэлс, джек даниэлс, jack daniels
chivas y: чивас, chivas
jameson: джеймсон, jameson
ballantines finest: баллантайнс, ballantines
double black: дабл блэк, double black
gold label: голд лейбл, gold label
jack daniels honey: джек мёд, jack honey
gentleman jack: джентльмен джек, gentleman jack
blue label: синяя этикетка, блю лейбл, blue label
chivas royal salute 21 y: роял салют, royal salute
glenfiddich y: гленфиддик, glenfiddich
macallan y: макаллан, макалан, macallan
heineken: хайнекен, heineken
budweiser: бадвайзер, budweiser
carlsberg: карлсберг, carlsberg
red horse: ред хорс, red horse
stella artois: стелла артуа, stella artois, стелла
amstel light: амстел, amstel
guinness: гиннесс, guinness
corona extra: корона, corona
peroni nastro azzurro: перони, peroni
smirnoff ice: смирнофф айс, smirnoff ice
bacardi breezer melon: бакарди бризер, bacardi breezer
asahi super dry: асахи, asahi
hoegaarden: хугарден, hoegaarden
bacardi white: бакарди белый, bacardi white
bacardi black: бакарди чёрный, bacardi black
bacardi gold: бакарди голд, bacardi gold
bacardi: бакарди, bacardi
captain morgan: капитан морган, captain morgan
malibu: малибу, malibu
martini bianco: мартини бьянко, martini bianco
martini: мартини
gordon: гордонс, gordons, gordon
bombay sapphire: бомбей сапфир, bombay sapphire, бомбей
hendrick: хендрикс, hendricks
gordon pink: розовый гордон, gordon pink
tanqueray: танкерей, tanqueray
monkey 47: манки 47, monkey 47
malfy con arancia: малфи апельсин, malfy arancia
malfy rosa: малфи роза, malfy rosa
malfy: малфи, malfy
drumshanbo gunpowder: драмшанбо, drumshanbo, gunpowder
jose cuervo silver: хосе куэрво серебро, jose cuervo silver
jose cuervo gold: хосе куэрво голд, jose cuervo gold
jose cuervo: хосе куэрво, jose cuervo
patron: патрон, patron
don julio blanco: дон хулио бланко, don julio blanco
don julio reposado: дон хулио репосадо, don julio reposado
don julio anejo: дон хулио аньехо, don julio anejo
don julio 1942: дон хулио 1942, don julio 1942
don julio: дон хулио, don julio
clase azul reposado: класе азул, clase azul
hennessy: хеннесси, hennessy
hennessy vsop: хеннесси всоп, hennessy vsop
hennessy vs: хеннесси вс, hennessy vs
hennessy xo: хеннесси хо, hennessy xo
remy martin vsop: реми мартен, remy martin, реми мартин
baileys: бейлис, baileys
amarula: амарула, amarula
jagermeister: егермейстер, егерь, jagermeister
aperol: апероль, aperol
arak touma: арак тума, arak touma
efe raki: эфе раки, efe raki, раки
moet brut: моэт брют, moet brut
moet rose: моэт розе, moet rose
moet ice: моэт айс, moet ice
moet: моэт, moet
veuve clicquot: вёв клико, вдова клико, veuve clicquot
ruinart blanc: руинар, ruinart
dom perignon: дом периньон, dom perignon
bottega: боттега, bottega
martini asti: мартини асти, martini asti
zonin prosecco: зонин, zonin
jacob creek: джейкоб крик, jacob creek
pinot grigio cesari: пино гриджо, pinot grigio
sauvignon blanc: совиньон блан, sauvignon blanc
calvet sancerre: сансер, sancerre
louis moreau chablis: шабли, chablis
le grand noir merlot: мерло, merlot
jacob creek shiraz: шираз, shiraz
chateau: шато, chateau
"""
ОПЕЧАТКИ = {
    "хеннеси всоп": ["Hennessy VSOP 1 ltr"], "хинесси": ["Hennessy VS 1 ltr", "Hennessy VSOP 1 ltr", "Hennessy XO 1 ltr"],
    "джэк дениелс": ["Jack Daniels 1 ltr", "Jack Daniels Honey 1 ltr"], "jack danials": ["Jack Daniels 1 ltr", "Jack Daniels Honey 1 ltr"],
    "макалэн 12": ["Macallan 12Y 0.7 ltr"], "карона": ["Corona Extra 0.355 bottle"], "короан": ["Corona Extra 0.355 bottle"],
    "мортини": ["Martini Bianco 1 ltr", "Martini Asti 0.75"], "апироль": ["Aperol 1 ltr"], "бэйлиз": ["Baileys 1 ltr"],
    "heniken": ["Heineken 0.33 can", "Heineken 0.33 bottle"], "jagermaister": ["Jagermeister 1 ltr"], "smirnof": ["Smirnoff Vodka 1 ltr", "Smirnoff Ice 0.275 bottle"],
    "хеннес": ["Hennessy VS 1 ltr", "Hennessy VSOP 1 ltr", "Hennessy XO 1 ltr"], "дом пер": ["Dom Perignon 0.75"], "бейлс": ["Baileys 1 ltr"],
    "блэклейбл": ["Black Label 1 ltr"], "jackdanielshoney": ["Jack Daniels Honey 1 ltr"], "водкаабсолют": ["Absolut 1 ltr"], "хайнекенбанка": ["Heineken 0.33 can"],
    "gordon's": ["Gordon's 1 ltr", "Gordon Pink 0.7 ltr"], "огрдон": ["Gordon's 1 ltr", "Gordon Pink 0.7 ltr"], "Hendrick’s": ["Hendrick's 1 ltr"], "J&B": ["J&B 1 ltr"], "Moët Rosé": ["Moet Rose 0.75"], "Jägermeister": ["Jagermeister 1 ltr"],
    "ЧЁРНАЯ ЭТИКЕТКА": ["Black Label 1 ltr"], "  Хеннесси   ХО ": ["Hennessy XO 1 ltr"], "пиво 0,5": ["Red Horse 0.5 can", "Carlsberg 0.5 can"],
    "джонни уокер": ["Red Label 1 ltr", "Black Label 1 ltr", "Double Black 1 ltr", "Gold Label 1 ltr", "Blue Label 1 ltr"], "johnnie walker blue": ["Blue Label 1 ltr"],
}
НОВЫЕ = """Jim Beam 1 ltr=джим бим;Finlandia 1 ltr=финляндия;Talisker 10Y 0.7 ltr=талискер;Lagavulin 16Y=лагавулин;Laphroaig 10Y=лафройг;Campari 1 ltr=кампари;Sambuca Molinari=самбука;Martell VS 1 ltr=мартель;Krug Grande Cuvee=круг;Cristal Louis Roederer=кристал;Maker's Mark 1 ltr=мейкерс марк;Woodford Reserve=вудфорд;Nikka Whisky=никка;Hibiki Harmony=хибики;Yamazaki 12Y=ямазаки;Glenlivet 12Y=гленливет;Glenmorangie 10Y=гленморанжи;Bushmills 1 ltr=бушмилс;Olmeca Gold=олмека;Sauza Silver=сауза;Espolon Blanco=эсполон;Casamigos Blanco=касамигос;Havana Club 7Y=гавана клаб;Zacapa 23=закапа;Diplomatico=дипломатико;Kraken 1 ltr=кракен;Bulldog Gin=бульдог;Beefeater 1 ltr=бифитер;Roku Gin=року;Nemiroff 1 ltr=немиров;Khortytsa=хортица;Tito's Vodka=титос;Ketel One=кетел уан;Disaronno=дисаронно;Kahlua 1 ltr=калуа;Limoncello=лимончелло;Becherovka=бехеровка;Fernet Branca=фернет бранка;Kilkenny 0.44 can=килкенни;Leffe Blonde=леффе;Paulaner 0.5 can=пауланер;Erdinger=эрдингер;Krombacher=кромбахер;Kronenbourg 1664=кроненбург;Blue Moon=блю мун;Tiger Beer=тайгер;Sol 0.33 bottle=сол;Desperados=десперадос;Strongbow=стронгбоу;Bollinger Brut=боланже;Mumm Brut=мумм;Piper Heidsieck=пайпер;Mondoro Asti=мондоро;Cinzano Bianco=чинзано;Lambrusco=ламбруско;Barolo=бароло;Rioja Crianza=риоха;Riesling Dr Loosen=рислинг;Cloudy Bay=клауди бэй;Penfolds Bin 28=пенфолдс;Parliament=парламент;Winston Blue=винстон;Camel=кэмел;Davidoff=давидофф;Heets Amber=хитс;Tsarskaya 1 ltr=царская;Ararat 5Y=арарат;Metaxa 7=метакса;Bell's 1 ltr=белс;White Horse=уайт хорс;Grant's=грантс;Teacher's=тичерс;Crown Royal=краун роял;Southern Comfort=саузерн комфорт;Oban 14Y=обан;Dalmore 12Y=далмор;Ardbeg 10Y=ардбег;Balvenie 12Y=балвени;Bombay Bramble=бомбей брамбл;Hennessy Paradis=хеннесси паради;Patron Anejo=патрон аньехо;Moet Nectar=моэт нектар;Absolut Citron=абсолют цитрон"""
НЕТ = ["ааа", "!!!", "кола", "чипсы", "самбука", "джим бим", "qwerty", "лёд", "сок"]

СЦЕНАРИЙ = r"""
const {блок, ввод, отбор, каталог, вопросы} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const код = блок + '\n' + ввод + `
var P = [], favs = new Set(), catFilter = null, showFavOnly = false, sortMode = 'none', lang = 'ru', вышло = null;
var window = {}, document = {activeElement: null};
const поле = {style: {}, value: '', classList: {add(){}, remove(){}}};
var el = id => id === 'p-grid' ? null : поле;
function hideSearchSuggest(){} function showSearchSuggest(){}
` + отбор + `вышло = list; }
return {задать(к){ P = к; }, найти(q, д){ д = д || {}; catFilter = д.cat || null; showFavOnly = !!д.fav; favs = new Set(д.fav || []); sortMode = д.sort || 'none'; onSearch(q); return вышло.map(p => p.id); }};`;
const стр = new Function(код)();
const out = вопросы.map(в => { if(в.каталог) стр.задать(в.каталог); else if(в.свой) стр.задать(каталог); return стр.найти(в.q, в.д); });
process.stdout.write(JSON.stringify(out));
"""


def куски(src):
    """Настоящий код страницы: блок поиска, onSearch и начало renderGrid до вёрстки."""
    a, b = src.index("const SEARCH_RU={"), src.index("function onSearch(val){")
    c, g = src.index("function clearSearch(){", b), src.index("function renderGrid(){")
    return "let searchQ='';\n" + src[a:b], src[b:c], src[g:src.index('  // Fixed "Clear favourites" footer', g)]


def слова_слов():
    for строка in СЛОВА.strip().splitlines():
        что, набирают = строка.split(": ", 1)
        for q in набирают.split(", "):
            yield q, что.split()


def проверить(src):
    """[(пункт, верно, что вышло, чего ждали)]"""
    имя = {p["id"]: p["name"] for p in КАТАЛОГ}
    вопросы, ответы, пункты = [], {}, []

    def спросить(ключ, q, д=None, **ещё):
        вопросы.append((ключ, {"q": q, "д": д, **ещё}))

    ключи = {}
    for n, v in НАЗВАНИЯ.items():
        if n in имя.values():
            for q in v.split("|"):
                спросить(("Б", q), q)
    for n in имя.values():
        спросить(("В", n), n)
    for q, _ in слова_слов():
        спросить(("Г", q), q)
    категории = {}
    for p in КАТАЛОГ:
        for к in (p["cat"], p["catE"]):
            категории.setdefault(к, []).append(p["id"])
    for к in категории:
        спросить(("Д", к), к)
    for q in ОПЕЧАТКИ:
        спросить(("Е", q), q)
    for q in НЕТ:
        спросить(("З", q), q)
    for q in ("бакарди", "хеннесси хо", "дон хулио 1942", "мартини асти", "джек", "виски", "rum", "gin", "вино", "ром", "чивас 12 лет", "джек дэниэлс огонь", "мёд", "цитрус",
              "белое вино", "гордон", "vs", "мартин", "хе"):
        спросить(("И", q), q)
    спросить(("К", "в категории"), "смирнофф", {"cat": "Пиво"})
    спросить(("К", "в избранном"), "моэт", {"fav": ["p86", "p74"]})
    спросить(("К", "по цене"), "хеннесси", {"sort": "desc"})
    спросить(("К", "пусто"), "   ")
    новые = [x.split("=") for x in НОВЫЕ.split(";")]
    for i, (n, q) in enumerate(новые):
        новая = {"id": "p900", "name": n, "nameE": n, "cat": "Виски", "catE": "Whisky", "desc": "", "descE": "", "price": 1, "stock": True}
        спросить(("Ж", q), q, None, каталог=КАТАЛОГ + [новая])
    бим = {"id": "p900", "name": "Jim Beam 1 ltr", "nameE": "Jim Beam 1 ltr", "cat": "Виски", "catE": "Whisky", "desc": "", "descE": "", "price": 1, "stock": True}
    спросить(("Ж", "джи"), "джи", None, каталог=КАТАЛОГ + [бим])
    было = [dict(p) for p in КАТАЛОГ]
    стало = [dict(p, name="Aurora 1 ltr", nameE="Aurora 1 ltr") if p["id"] == "p1" else dict(p) for p in КАТАЛОГ]
    спросить(("Л", "до"), "абсолют", None, каталог=было)
    спросить(("Л", "новое"), "аврора", None, каталог=стало)
    спросить(("Л", "старое"), "абсолют")

    блок, ввод, отбор = куски(src)
    r = subprocess.run(["node", "-e", СЦЕНАРИЙ], capture_output=True, text=True, timeout=120, input=json.dumps(
        {"блок": блок, "ввод": ввод, "отбор": отбор, "каталог": КАТАЛОГ, "вопросы": [dict(в, свой=(i == 0)) for i, (_, в) in enumerate(вопросы)]}))
    if r.returncode or not r.stdout.strip():
        raise RuntimeError((r.stderr or "нет ответа")[-300:])
    for (ключ, _), о in zip(вопросы, json.loads(r.stdout)):
        ответы[ключ] = о
    назв = lambda ids: [имя.get(i, i) for i in ids]

    def eq(п, дали, ждём):
        пункты.append((п, дали == ждём, дали, ждём))

    eq("А в коде поиска нет номеров позиций", re.findall(r"\bp\d+\b", блок + ввод), [])
    eq("Б у каждой позиции каталога есть русское название в этой проверке", [n for n in имя.values() if n not in НАЗВАНИЯ], [])
    for n, v in НАЗВАНИЯ.items():
        if n in имя.values():
            eq(f"Б {n}: первой на «{v.replace('|', '», «')}»", {q: назв(ответы[("Б", q)][:1]) for q in v.split("|")}, {q: [n] for q in v.split("|")})
    eq("В каждая позиция — первая по собственному названию", [n for i, n in имя.items() if (ответы[("В", n)] or [0])[0] != i], [])
    for q, что in слова_слов():
        свои = {i for i, n in имя.items() if all(w in n.lower() for w in что)}
        eq(f"Г «{q}»: впереди весь {' '.join(что)}", (bool(свои), sorted(назв(ответы[("Г", q)][:len(свои)]))), (True, sorted(назв(свои))))
    слово = lambda p: {p2.lower() for p2 in re.findall(r"[A-Za-zА-Яа-яЁё]+", p["name"] + " " + p["desc"] + " " + p["descE"])}
    пара = {}
    for p in КАТАЛОГ:
        пара[p["cat"]] = пара[p["catE"]] = {p["cat"].lower(), p["catE"].lower()}
    for к, ids in категории.items():
        о = ответы[("Д", к)]
        лишние = [имя[i] for i in о[len(ids):] if not слово(next(p for p in КАТАЛОГ if p["id"] == i)) & пара[к]]
        eq(f"Д «{к}»: вся категория в порядке витрины, дальше — только где это слово написано", (о[:len(ids)], лишние), (ids, []))
    for q, ждём in ОПЕЧАТКИ.items():
        eq(f"Е «{q}»", назв(ответы[("Е", q)]), ждём)
    eq("Ж незнакомые бренды находятся по-русски — первыми", [f"{q} / {n}" for n, q in новые if (ответы[("Ж", q)] or [0])[0] != "p900"], [])
    eq("Ж новый бренд виден, пока его ещё набирают: «джи» — Jim Beam", "p900" in ответы[("Ж", "джи")], True)
    for q in НЕТ:
        eq(f"З «{q}» — ничего", назв(ответы[("З", q)]), [])
    и = {q: назв(о) for (г, q), о in ответы.items() if г == "И"}
    eq("И «бакарди»: ром, потом бризер", и["бакарди"], ["Bacardi White 1 ltr", "Bacardi Black 1 ltr", "Bacardi Gold 1 ltr", "Bacardi Breezer Melon 0.275 bottle"])
    eq("И «хеннесси хо»: только XO", и["хеннесси хо"], ["Hennessy XO 1 ltr"])
    eq("И «дон хулио 1942», «мартини асти» — ровно они", и["дон хулио 1942"] + и["мартини асти"], ["Don Julio 1942 70/75cl", "Martini Asti 0.75"])
    eq("И «джек»: сперва Jack Daniels, за ним остальные Джеки", и["джек"], ["Jack Daniels 1 ltr", "Gentleman Jack 1 ltr", "Jack Daniels Honey 1 ltr"])
    eq("И «мартин»: сперва Remy Martin — это слово целиком, за ним Martini", и["мартин"], ["Remy Martin VSOP 1 ltr", "Martini Bianco 1 ltr", "Martini Asti 0.75"])
    eq("И «хе» — всё, что с этого начинается", sorted(и["хе"]), sorted(n for n in имя.values() if n.startswith("He")))
    eq("И «виски»: в конце — Baileys, он на виски", и["виски"][-1:], ["Baileys 1 ltr"])
    eq("И «rum» — без Drumshanbo, «gin» — без Guinness", [n for n in и["rum"] + и["gin"] if n.startswith(("Drum", "Guin")) and n in и["rum"] or n.startswith("Guin")], [])
    eq("И «вино» и «ром» водку не показывают", [n for n in и["вино"] + и["ром"] if n in НАЗВАНИЯ and next(p for p in КАТАЛОГ if p["name"] == n)["cat"] == "Водка"], [])
    eq("И «чивас 12 лет» — Chivas 12Y, «vs» — Hennessy VS раньше VSOP", (и["чивас 12 лет"][:1], и["vs"][:1]), (["Chivas Regal 12Y 1 ltr"], ["Hennessy VS 1 ltr"]))
    eq("И одного слова нет в каталоге — позиции, где нашлось больше всего", и["джек дэниэлс огонь"], ["Jack Daniels 1 ltr", "Jack Daniels Honey 1 ltr"])
    eq("И «гордон»: Gordon's, потом Pink", и["гордон"], ["Gordon's 1 ltr", "Gordon Pink 0.7 ltr"])
    eq("И «мёд»: сперва Honey, за ним — где мёд в описании", (и["мёд"][:1], len(и["мёд"]) > 1), (["Jack Daniels Honey 1 ltr"], True))
    eq("К «цитрус» — все, у кого слово с этого начинается в описании", sorted(ответы[("И", "цитрус")]),
       sorted(p["id"] for p in КАТАЛОГ if re.search(r"(?<![а-яё])цитрус", p["desc"].lower())))
    eq("К «белое вино» — вина, у которых «белое» в описании", sorted(ответы[("И", "белое вино")]),
       sorted(p["id"] for p in КАТАЛОГ if p["cat"] == "Вино" and re.search(r"(?<![а-яё])белое(?![а-яё])", p["desc"].lower())))
    eq("К в категории «Пиво» «смирнофф» — только Ice", назв(ответы[("К", "в категории")]), ["Smirnoff Ice 0.275 bottle"])
    eq("К в избранном «моэт» — только избранный Moet", назв(ответы[("К", "в избранном")]), ["Moet Rose 0.75"])
    цены = {p["id"]: p["price"] for p in КАТАЛОГ}
    о = ответы[("К", "по цене")]
    eq("К сортировка по цене поверх поиска", (len(о), [цены[i] for i in о]), (3, sorted((цены[i] for i in о), reverse=True)))
    eq("К пробелы — это не запрос: весь каталог", len(ответы[("К", "пусто")]), len(КАТАЛОГ))
    eq("Л каталог перечитали: новое название находится, прежнее — нет",
       (ответы[("Л", "до")][:1], ответы[("Л", "новое")][:1], "p1" in ответы[("Л", "старое")]), (["p1"], ["p1"], False))
    return пункты


def _раз(s, было, стало):
    assert s.count(было) == 1, f"место порчи встречается {s.count(было)} раз: {было[:60]}"
    return s.replace(было, стало)


ПОРЧИ = (
    ("таблица снова по номерам", "  marlboro:'мальборо',", "  marlboro:'мальборо',p91:'хеннесси',"),
    ("«вдова» пропала из таблицы", "veuve:'вёв вдова'", "veuve:'вёв'"),
    ("«шато» приписано сигаретам", "marlboro:'мальборо'", "marlboro:'мальборо шато'"),
    ("Johnnie Walker забыт у Double Black", "double:'дабл двойной johnnie johnny walker джонни уокер волкер'", "double:'дабл двойной'"),
    ("«ё» и «е» — разные буквы", ".normalize('NFD').replace(/[\\u0300-\\u036f'’`´&]/g,'')", ".replace(/['’`´&]/g,'')"),
    ("апостроф и «&» разрывают слово", "[\\u0300-\\u036f'’`´&]", "[\\u0300-\\u036f]"),
    ("«0,7» — не «0.7»", ".replace(/(\\d),(?=\\d)/g,'$1.')", ""),
    ("кириллица не читается", ".replace(/[а-я]/g,c=>SRCH_LAT[c])", ""),
    ("«дж» читается по буквам", "w.replace(/дж/g,'j')", "w"),
    ("«c» не читается как «к»", ".replace(/c(?!h)/g,'k')", ""),
    ("удвоенные буквы важны", "  return s.replace(/([a-z])\\1+/g,'$1');", "  return s;"),
    ("недописанное слово не ищется", "v.startsWith(q[0])||like&&(q[0]>='а'||v<'а')?3:", ""),
    ("середина слова — как начало", "q[0].length>2&&v.includes(q[0])?1:0", "q[0].length>2&&v.includes(q[0])?3:0"),
    ("латинское «gin» — это «гиннесс»", "like&&(q[0]>='а'||v<'а')?3", "like?3"),
    ("слитное не разбирается", "(w[1].length>4&&srchGlue(w[1],x.name.concat(x.cat),0)?3:0)", "0"),
    ("в слитном теряется общая буква", "||srchGlue(s.slice(w.length-1),words,1)", ""),
    ("опечатка не прощается", "max=n<4||/\\d/.test(a)?0:n<7?1:2", "max=0"),
    ("прощается что угодно", "max=n<4||/\\d/.test(a)?0:n<7?1:2", "max=n<3?0:4"),
    ("буквы местами — две ошибки", "        if(i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])next[j]=Math.min(next[j],old[j-2]+1);\n", ""),
    ("берём не самое похожее", "rest.filter(r=>r.near===near)", "rest.filter(r=>r.near<Infinity)"),
    ("«ааа» — это «а»", "return [w,s.length>1||w.length<2?s:w];", "return [w,s];"),
    ("длинное название не позже короткого", "score:sum*20-(own?x.len:0)", "score:sum*20"),
    ("точное слово не важнее начала", "score:sum*20-(own?x.len:0)", "score:-(own?x.len:0)"),
    ("категория переставляется по длине названий", "if(n>c&&!/\\d/.test(w[0]))own=true;", "own=true;"),
    ("совпадение серединой остаётся рядом с точным", "  if(full.some(r=>r.low>1))full=full.filter(r=>r.low>1);", "  "),
    ("описания — раньше названий", "return out(full).concat(out(inDesc(true)));", "return out(inDesc(true)).concat(out(full));"),
    ("описания при точных — по началу слова", "return out(full).concat(out(inDesc(true)));", "return out(full).concat(out(inDesc(false)));"),
    ("слова из описаний не ищутся", "  if(desc.length)return out(desc);\n", ""),
    ("в описаниях — только целое слово", "||!exact&&v.startsWith(w[0])", ""),
    ("одно найденное слово из трёх — уже находка", "return most?out(rest.filter(r=>r.found===most)):[];", "return most?out(rest.filter(r=>r.found>0)):[];"),
    ("ничего нет — показываем весь каталог", "return most?out(rest.filter(r=>r.found===most)):[];", "return out(rest.filter(r=>r.found===most));"),
    ("поиск не смотрит на категорию и избранное", "if(searchQ)list=srchList(list,searchQ);", "if(searchQ)list=srchList([...P],searchQ);"),
    ("набранное не применяется к витрине", "  if(searchQ)list=srchList(list,searchQ);\n", ""),
    ("слова позиции запоминаются по номеру", None, None),
)


def испортить(src, порча):
    имя, было, стало = порча
    if было is None:
        s = _раз(src, "const _srchIdx=new WeakMap();", "const _srchIdx=new Map();")
        return _раз(_раз(s, "let x=_srchIdx.get(p);", "let x=_srchIdx.get(p.id);"), "_srchIdx.set(p,x);", "_srchIdx.set(p.id,x);")
    return _раз(src, было, стало)


def main():
    src = open(СТРАНИЦА, encoding="utf-8").read()
    пункты, плохо = проверить(src), 0
    for имя, ok, дали, ждём in пункты:
        if not ok:
            print(f"  ПРОВАЛ {имя}: {str(дали)[:300]} ≠ {str(ждём)[:300]}")
            плохо += 1
    print(f"  пунктов {len(пункты)}, провалов {плохо}")
    порчи = () if "--без-порч" in sys.argv else ПОРЧИ

    def одна(порча):
        try:
            return порча[0], [п for п, ok, _, _ in проверить(испортить(src, порча)) if not ok], None
        except Exception as e:
            return порча[0], [], str(e)[:200]
    with ThreadPoolExecutor(4) as x:
        for имя, упали, сбой in x.map(одна, порчи):
            if сбой or not упали:
                print(f"  ПРОВАЛ порча «{имя}» " + (f"оборвала сценарий — это не поимка: {сбой}" if сбой else "не поймана")); плохо += 1
            else:
                print(f"  ok   порча «{имя}» поймана ({len(упали)}): {упали[0][:110]}")
    print()
    if плохо:
        print(f"ПРОВАЛОВ: {плохо}")
        return 1
    print(f"ВСЁ ВЕРНО — пунктов {len(пункты)}, порч поймано {len(порчи)} из {len(ПОРЧИ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
