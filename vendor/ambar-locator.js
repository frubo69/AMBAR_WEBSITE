/* Локатор: где люди, карточка человека, маршрут за день, режим тетриса. Один на STAR и оператора, телефон и планшет.
   По пакету «Режим тетриса и Локатор» (31 дек 2026). Живёт в своей тени: стили страницы его не трогают, его — страницу.
   Точки, маршруты и решения приходят от страницы (AmbarLocator.open), своих запросов он не делает — кроме плиток карты.
   Правишь — подними ?v= на обеих страницах. */
;(function(){
'use strict';
const LOCATOR_CSS=":host{all:initial;position:absolute;inset:0;display:block;pointer-events:auto}\n#ambar-locator{position:absolute;inset:0;font:500 14px/1.35 LcManrope,Manrope,sans-serif;--nums:LcGrotesk,\"Space Grotesk\",LcManrope,Manrope,sans-serif;-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums;-webkit-text-size-adjust:100%;text-size-adjust:100%}\n#ambar-locator,#ambar-locator *,#ambar-locator *::after,#ambar-locator *::before{box-sizing:border-box}\n#ambar-locator [hidden]{display:none!important}\n#ambar-locator button{appearance:none;-webkit-appearance:none;color:inherit;background:none;border:0;margin:0;padding:0;cursor:pointer;font:inherit;letter-spacing:inherit;-webkit-tap-highlight-color:transparent}\n#ambar-locator :focus-visible{outline:2px solid var(--gold);outline-offset:-3px}\n#ambar-locator svg{display:block;flex:none;pointer-events:none}\n#ambar-locator .lc-phone{position:absolute;inset:0;overflow:hidden;isolation:isolate;color:var(--ink);-webkit-user-select:none;user-select:none;-webkit-touch-callout:none;touch-action:none}\n#ambar-locator .lc-stage{position:absolute;inset:0;overflow:hidden;background:var(--cover)}\n#ambar-locator [data-theme=\"dark\"]{\n--text:#F1EDE9; --sub:#D8D2E0; --gold:#EDD39D; --ok:#74EBB2; --off:#A9A3B4; --bad:#FFB3AA;\n--tint:22 19 32; --hi:255 255 255; --fill:rgb(255 255 255/.075); --line:rgb(255 255 255/.10);\n--btn:#3D3749; --thumb:rgb(255 255 255/.18); --danger:#C9453B; --halo:#14121C;\n--shadow:0 12px 34px rgb(0 0 0/.40),0 2px 6px rgb(0 0 0/.28);\n--a:.44; --br:1.16; --sheet-a:.58; --sheet-br:1}\n#ambar-locator [data-theme=\"light\"]{\n--text:#1F1B24; --sub:#4E4758; --gold:#6F4E14; --ok:#08613A; --off:#655F70; --bad:#A11F18;\n--tint:247 244 240; --hi:255 255 255; --fill:rgb(255 255 255/.62); --line:rgb(30 20 40/.09);\n--btn:#FFFFFF; --thumb:rgb(255 255 255/.94); --danger:#C9453B; --halo:#FFFFFF;\n--shadow:0 12px 30px rgb(50 40 30/.20),0 1px 3px rgb(50 40 30/.16);\n--a:.40; --br:1; --sheet-a:.54; --sheet-br:1.04}\n#ambar-locator [data-map=\"satellite\"]{--a:.62; --sheet-a:.82}\n#ambar-locator .lc-glass{--r:24px; --blur:14px; position:absolute; border-radius:var(--r); color:var(--text);\nbackground:linear-gradient(180deg,rgb(var(--hi)/.16),rgb(var(--hi)/.02) 46%,rgb(var(--hi)/.09)),rgb(var(--tint)/var(--a));\n-webkit-backdrop-filter:blur(var(--blur)) saturate(190%) brightness(var(--br));\nbackdrop-filter:blur(var(--blur)) saturate(190%) brightness(var(--br));\nbox-shadow:inset 0 1px 1px rgb(var(--hi)/.22),inset 0 0 16px rgb(var(--hi)/.08),inset 0 -8px 14px -10px rgb(var(--hi)/.38),var(--shadow)}\n#ambar-locator .lc-glass::before{content:\"\"; position:absolute; inset:0; z-index:2; padding:1px; border-radius:inherit; pointer-events:none;\nbackground:conic-gradient(from 305deg,rgb(var(--hi)/.85),rgb(var(--hi)/.26) 13%,rgb(var(--hi)/.09) 32%,rgb(var(--hi)/.50) 50%,rgb(var(--hi)/.22) 62%,rgb(var(--hi)/.09) 82%,rgb(var(--hi)/.85));\n-webkit-mask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0);\nmask:linear-gradient(#000 0 0) content-box exclude,linear-gradient(#000 0 0)}\n#ambar-locator [data-theme=\"light\"] .lc-glass::before{background:conic-gradient(from 305deg,#FFF,rgb(255 255 255/.75) 20%,rgb(110 90 80/.18) 40%,rgb(255 255 255/.95) 52%,rgb(110 90 80/.16) 78%,#FFF)}\n#ambar-locator .lc-glass.is-down{background:radial-gradient(38px 38px at var(--mx,60%) var(--my,40%),rgb(var(--hi)/.55),rgb(var(--hi)/.10) 70%),rgb(var(--tint)/.30); transform:scale(1.06)}\n@media (prefers-reduced-transparency:reduce){#ambar-locator .lc-glass{-webkit-backdrop-filter:none; backdrop-filter:none; background:rgb(var(--tint)/.97)}}\n@media (prefers-contrast:more){#ambar-locator .lc-glass{--a:.9; --sheet-a:.96} #ambar-locator .lc-glass::before{background:rgb(var(--hi)/.7)}}\n#ambar-locator .lc-map {\n--lc-map-t:1; --lc-pin-ease:cubic-bezier(.2,.8,.2,1);\n--lc-label-ink:#f6f3f1; --lc-label-halo:#15131d;\n--lc-p-green:#3ed98a; --lc-p-dark:#06281a; --lc-p-mint:#93f3c2;\n--lc-p-gray:#5b5564; --lc-p-rim:#a39dae; --lc-p-pale:#f1edf5;\n--lc-p-red:#fa877f; --lc-p-wine:#330a06; --lc-p-white:#fff;\n--lc-p-gold:#ffe1a0; --lc-p-brown:#422911;\n--lc-p-ink:#1f1b24; --lc-p-shadow:0 4px 14px rgb(0 0 0/.42),0 1px 3px rgb(0 0 0/.15);\n--lc-p-stop:#17131f; --lc-p-num:#f3e3bf; --lc-p-stop-rim:#f0ddb4;\n--lc-p-order:#62e6a4; --lc-p-order-num:#b9f6d6;\nposition:absolute; inset:0; z-index:0; overflow:hidden; touch-action:none;\nuser-select:none; -webkit-user-select:none; -webkit-touch-callout:none;\n-webkit-tap-highlight-color:transparent; cursor:grab; outline:none;\n}\n#ambar-locator .lc-map.lc-map-light {\n--lc-label-ink:#201925; --lc-label-halo:#fff;\n--lc-p-shadow:0 5px 13px rgb(42 30 25/.23),0 1px 3px rgb(42 30 25/.18);\n}\n#ambar-locator .lc-map.lc-map-sat {\n--lc-label-ink:#fff; --lc-label-halo:#1e1a20;\n}\n#ambar-locator .lc-map.lc-map-moving, #ambar-locator .lc-map.lc-map-moving *{cursor:grabbing}\n#ambar-locator .lc-map-canvas, #ambar-locator .lc-map-pins {\nposition:absolute; inset:0; width:100%; height:100%; display:block; pointer-events:none;\n}\n#ambar-locator .lc-map-anchor{position:absolute; left:0; top:0; width:0; height:0; pointer-events:none}\n#ambar-locator .lc-pin, #ambar-locator .lc-stop{\nbox-sizing:border-box; position:absolute; left:0; top:0; padding:0; margin:0;\ndisplay:flex; align-items:center; justify-content:center;\ntext-indent:0; white-space:nowrap; letter-spacing:0; text-align:center;\nappearance:none; -webkit-appearance:none; user-select:none; pointer-events:auto;\ncursor:pointer; touch-action:none; transform:translate(-50%,-50%);\ntransition:transform calc(180ms * var(--lc-map-t)) var(--lc-pin-ease),\ncolor calc(400ms * var(--lc-map-t)), background-color calc(400ms * var(--lc-map-t)),\nborder-color calc(400ms * var(--lc-map-t)), width calc(450ms * var(--lc-map-t)) var(--lc-pin-ease),\nheight calc(450ms * var(--lc-map-t)) var(--lc-pin-ease), box-shadow calc(250ms * var(--lc-map-t));\n}\n#ambar-locator .lc-pin::before, #ambar-locator .lc-stop::before{\ncontent:\"\"; position:absolute; inset:-5px; border-radius:inherit;\n}\n#ambar-locator .lc-pin:focus-visible, #ambar-locator .lc-stop:focus-visible{\noutline:3px solid var(--lc-p-white); outline-offset:3px;\n}\n#ambar-locator .lc-pin{\n--lc-face:var(--lc-p-green); --lc-ink:var(--lc-p-dark); --lc-mark:var(--lc-p-mint);\n--lc-rim:var(--lc-p-white); --lc-code:var(--lc-p-dark);\nwidth:40px; height:40px; border-radius:24px;\nfont:600 13.5px/1 LcGrotesk,\"Space Grotesk\",LcManrope,Manrope,sans-serif;\n}\n#ambar-locator .lc-pin-face{\nposition:absolute; inset:0; border-radius:inherit; pointer-events:none; opacity:var(--lc-pin-alpha,1);\nbackground:var(--lc-face); color:var(--lc-ink); border:2.5px solid var(--lc-rim);\nbox-shadow:var(--lc-p-shadow), inset 0 0 0 .4px var(--lc-rim);\ntransition:opacity calc(260ms * var(--lc-map-t)),color calc(400ms * var(--lc-map-t)),\nbackground-color calc(400ms * var(--lc-map-t)),border-color calc(400ms * var(--lc-map-t));\n}\n#ambar-locator .lc-pin-badge{\nposition:absolute; top:-8px; width:23px; height:23px; display:grid; place-items:center;\nborder:1.5px solid var(--lc-p-white); border-radius:50%;\nbox-shadow:0 1px 5px #140b1666,0 0 0 1px #211a2424;\n}\n#ambar-locator .lc-pin-exit svg{stroke-width:2.4}\n#ambar-locator .lc-pin-game{\nwidth:22px; height:22px; left:-7px; background:var(--lc-p-red); color:var(--lc-p-wine);\n}\n#ambar-locator .lc-pin-exit{\nwidth:20px; height:20px; right:-8px; background:#fff; color:#8E282B;\n}\n#ambar-locator .lc-pin-request-left .lc-pin-exit{right:auto; left:-8px}\n#ambar-locator .lc-pin.lc-pin-off{\n--lc-face:var(--lc-p-gray); --lc-ink:var(--lc-p-pale); --lc-mark:var(--lc-p-pale);\n--lc-rim:var(--lc-p-rim); --lc-code:var(--lc-p-ink);\n}\n#ambar-locator .lc-pin.lc-pin-hidden{\n--lc-face:var(--lc-p-red); --lc-ink:var(--lc-p-wine); --lc-mark:var(--lc-p-red);\n--lc-code:var(--lc-p-wine);\n}\n#ambar-locator .lc-pin.lc-pin-group{\nwidth:44px; height:44px;\n--lc-face:var(--lc-p-white); --lc-ink:var(--lc-p-ink); --lc-rim:var(--lc-p-green);\nfont-size:16px;\n}\n#ambar-locator .lc-pin.lc-pin-group.lc-pin-off{--lc-rim:var(--lc-p-rim)}\n#ambar-locator .lc-pin b{\nposition:absolute; left:calc(50% - 16px); top:calc(50% - 16px);\ndisplay:grid; place-items:center; width:32px; height:32px; border-radius:50%;\nfont:inherit; transition:left calc(450ms * var(--lc-map-t)) var(--lc-pin-ease),\ncolor calc(250ms * var(--lc-map-t)), background-color calc(250ms * var(--lc-map-t));\n}\n#ambar-locator .lc-pin b svg{display:block; pointer-events:none}\n#ambar-locator .lc-pin-label{\nwidth:0; position:absolute; left:45px; top:0; bottom:0;\ndisplay:flex; align-items:center; overflow:hidden; opacity:0;\nfont:700 15.5px/1.1 LcManrope,Manrope,sans-serif; letter-spacing:-.02em;\ntransition:width calc(400ms * var(--lc-map-t)) var(--lc-pin-ease), opacity calc(130ms * var(--lc-map-t));\n}\n#ambar-locator .lc-pin.lc-pin-selected{width:var(--lc-pill); height:44px}\n#ambar-locator .lc-pin-selected b{\nleft:5px; font-size:12.5px; color:var(--lc-mark); background-color:var(--lc-code);\n}\n#ambar-locator .lc-pin-selected .lc-pin-label{\nopacity:1; width:calc(var(--lc-pill) - 48px);\ntransition:width calc(450ms * var(--lc-map-t)) var(--lc-pin-ease),\nopacity calc(250ms * var(--lc-map-t)) calc(55ms * var(--lc-map-t));\n}\n#ambar-locator .lc-pin-name{\nposition:absolute; top:23px; left:0; transform:translateX(-50%);\nwhite-space:nowrap; pointer-events:none; font:600 12px/16px LcManrope,Manrope,sans-serif;\ncolor:var(--lc-label-ink); -webkit-text-stroke:2px var(--lc-label-halo); paint-order:stroke fill;\ntext-shadow:0 0 3px var(--lc-label-halo),0 0 3px var(--lc-label-halo),0 1px 6px var(--lc-label-halo);\ntransition:opacity calc(130ms * var(--lc-map-t));\n}\n#ambar-locator .lc-stop{\nwidth:26px; height:26px; border-radius:50%; font:600 12.5px/1 LcGrotesk,\"Space Grotesk\",sans-serif;\ncolor:var(--lc-p-num); background:var(--lc-p-stop); border:2px solid var(--lc-p-stop-rim);\nbox-shadow:0 2px 8px rgb(0 0 0/.5);\n}\n#ambar-locator .lc-stop::before{inset:-11px}\n#ambar-locator .lc-stop.lc-stop-order{border-color:var(--lc-p-order); color:var(--lc-p-order-num)}\n#ambar-locator .lc-stop.lc-stop-end{box-shadow:0 0 0 3px rgb(255 255 255/.21),0 2px 10px rgb(0 0 0/.62)}\n#ambar-locator .lc-stop.lc-stop-picked{\ntransform:translate(-50%,-50%) scale(1.25);\nbox-shadow:0 0 0 4px rgb(255 241 207/.24),0 3px 12px rgb(0 0 0/.54);\n}\n@media (hover:hover) and (pointer:fine){\n#ambar-locator .lc-map:not(.lc-map-reduce) .lc-pin:hover,\n#ambar-locator .lc-map:not(.lc-map-reduce) .lc-stop:not(.lc-stop-picked):hover{\ntransform:translate(-50%,-50%) scale(1.07)\n}\n}\n#ambar-locator .lc-map:not(.lc-map-reduce) .lc-map-anchor.lc-pressed button{\ntransform:translate(-50%,-50%) scale(.94)\n}\n#ambar-locator .lc-map.lc-map-reduce .lc-pin, #ambar-locator .lc-map.lc-map-reduce .lc-pin *,\n#ambar-locator .lc-map.lc-map-reduce .lc-stop{\ntransition:background-color calc(200ms * var(--lc-map-t)),color calc(200ms * var(--lc-map-t)),\nopacity calc(200ms * var(--lc-map-t));\n}\n#ambar-locator .lc-map.lc-map-reduce .lc-stop.lc-stop-picked{transform:translate(-50%,-50%)}\n#ambar-locator .lc-map-echo{\nposition:absolute; height:40px; width:40px; left:0; top:0; border-radius:50%;\nborder:2px solid var(--lc-p-green); pointer-events:none; margin:-20px;\n}\n#ambar-locator .lc-map-echo.lc-map-echo-hidden{border-color:var(--lc-p-red)}\n#ambar-locator .lc-rtBody, #ambar-locator .lc-rtRail, #ambar-locator .lc-rtPop{\n--rt-move:#E8CB90;\n--rt-stop:#C9C1D1;\n--rt-visit:#8E86A0;\n--rt-order:#62E6A4;\n--rt-base:#5F586B;\n--rt-gap:repeating-linear-gradient(116deg,#f99091 0 3px,rgb(249 144 145/.24) 3px 6px);\n--rt-marker:#FFF;\n--rt-glow:0 1px 5px #17131f40,0 0 13px #fff9;\n--rt-calendar-ink:#322617;\ncolor:var(--ink);\nfont-variant-numeric:tabular-nums;\n-webkit-user-select:none;\nuser-select:none;\n-webkit-tap-highlight-color:transparent;\n}\n#ambar-locator .lc-rtBody{\npadding:0 0 20px;\nposition:relative;\nwidth:100%;\nbox-sizing:border-box;\n}\n#ambar-locator .lc-rtBody button{\ndisplay:flex;\nalign-items:center;\njustify-content:center;\nmin-width:44px;\nmin-height:44px;\npadding:0;\nborder:none;\nborder-radius:24px;\nfont:inherit;\ncolor:inherit;\nbackground:transparent;\ntouch-action:manipulation;\ncursor:pointer;\n}\n#ambar-locator .lc-rtBody button:disabled{opacity:.30;cursor:default}\n#ambar-locator .lc-rtBody button:focus-visible, #ambar-locator .lc-rtBar:focus-visible, #ambar-locator .lc-rtCard:focus-visible{outline:2px solid var(--gold);outline-offset:-2px}\n#ambar-locator .lc-rtViewport, #ambar-locator .lc-rtCard, #ambar-locator .lc-rtCalGrid{overflow:hidden;touch-action:none}\n#ambar-locator .lc-rtTrack{position:relative}\n#ambar-locator .lc-rtGuest{position:absolute;top:0;width:100%;pointer-events:none}\n#ambar-locator .lc-rtDayHead{\nheight:48px;\ndisplay:flex;\nalign-items:center;\njustify-content:space-between;\ncolor:var(--gold);\nfont-size:15px;\nline-height:20px;\nfont-weight:650;\nletter-spacing:-.02em;\n}\n#ambar-locator .lc-rtDayHead .lc-rtDate{padding:0 15px;gap:8px;letter-spacing:inherit}\n#ambar-locator .lc-rtDayHead .lc-rtDate:not(.lc-rtPast){color:var(--ink)}\n#ambar-locator .lc-rtDayHead .lc-rtDate svg{color:var(--gold)}\n#ambar-locator .lc-rtDayHead button:disabled{color:var(--sub);opacity:.48}\n#ambar-locator .lc-rtStats{\ndisplay:grid;\ngrid-template-columns:repeat(3,minmax(0,1fr));\npadding:11px 0 14px;\n}\n#ambar-locator .lc-rtStats>div{padding-left:14px;min-width:0}\n#ambar-locator .lc-rtStats>div+div{border-left:1px solid var(--line)}\n#ambar-locator .lc-rtStats b{\ndisplay:block;\nfont-family:var(--nums);\nfont-weight:500;\nfont-size:26px;\nline-height:30px;\nletter-spacing:-.025em;\n}\n#ambar-locator .lc-rtStats>div:first-child b{color:var(--gold)}\n#ambar-locator .lc-rtStats span{display:block;color:var(--sub);font-size:12.5px;line-height:18px;font-weight:400}\n#ambar-locator .lc-rtCard{border-radius:24px;background:var(--fill);cursor:grab}\n#ambar-locator .lc-rtCard:active{cursor:grabbing}\n#ambar-locator .lc-rtReadout{\npadding:0 14px;\ndisplay:flex;\njustify-content:center;\nflex-direction:column;\nmin-height:64px;\nbox-sizing:border-box;\n}\n#ambar-locator .lc-rtReadout>div{display:flex;align-items:baseline;justify-content:space-between;gap:5px}\n#ambar-locator .lc-rtReadout strong{font-size:16px;line-height:21px;font-weight:650;letter-spacing:-.018em}\n#ambar-locator .lc-rtReadout time{\nflex:none;\ncolor:var(--gold);\nfont-family:var(--nums),LcManrope,Manrope,sans-serif;\nfont-weight:500;\nline-height:20px;\nfont-size:15px;\nletter-spacing:-.012em;\n}\n#ambar-locator .lc-rtReadout time span{font:600 14px/20px LcManrope,Manrope,sans-serif}\n#ambar-locator .lc-rtReadout small{display:block;font-size:13px;line-height:18px;font-weight:400;margin-top:1px;color:var(--sub);overflow-wrap:anywhere}\n#ambar-locator .lc-rtEmpty{padding:21px 5px 25px;color:var(--sub);text-align:center;font-size:15px;line-height:20px;font-weight:500}\n#ambar-locator .lc-rtEmpty:last-child{padding-bottom:12px}\n#ambar-locator .lc-rtStatic{background:var(--fill);border-radius:24px}\n#ambar-locator .lc-rtBar{\ndisplay:block;\nposition:relative;\nbox-sizing:border-box;\nheight:60px;\npadding:18px 4px 0;\nborder-radius:14px;\ncursor:ew-resize;\ntouch-action:none;\n}\n#ambar-locator .lc-rtFold .lc-rtBar{height:52px;padding-top:10px}\n#ambar-locator .lc-rtStrip{\nheight:14px;\nborder-radius:7px;\ndisplay:flex;\noverflow:hidden;\ngap:2px;\n}\n#ambar-locator .lc-rtStrip i{\ndisplay:block;\nmin-width:6px;\nflex-basis:0;\nflex-shrink:1;\ntransition:opacity calc(.16s * var(--lc-rtSpeed,1)) ease-out;\n}\n#ambar-locator .lc-rtMove{background:var(--rt-move)}\n#ambar-locator .lc-rtStop{background:var(--rt-stop)}\n#ambar-locator .lc-rtVisit{background:var(--rt-visit)}\n#ambar-locator .lc-rtOrder{background:var(--rt-order)}\n#ambar-locator .lc-rtBase{background:var(--rt-base)}\n#ambar-locator .lc-rtGap{background:var(--rt-gap)}\n#ambar-locator .lc-rtStrip.lc-rtPicked i:not(.lc-rtOn){opacity:.45}\n#ambar-locator .lc-rtTimes{\ndisplay:flex;\njustify-content:space-between;\nfont-family:var(--nums);\nfont-size:12.5px;\nfont-weight:500;\nline-height:16px;\nmargin-top:7px;\ncolor:var(--sub);\n}\n#ambar-locator .lc-rtCursor{\ndisplay:block;\nposition:absolute;\npointer-events:none;\nleft:4px;\ntop:5px;\nwidth:4px;\nheight:40px;\nmargin-left:-2px;\nborder-radius:3px;\nbackground:var(--rt-marker);\nbox-shadow:var(--rt-glow);\n}\n#ambar-locator .lc-rtCursor[hidden], #ambar-locator .lc-rtPop[hidden]{display:none}\n#ambar-locator .lc-rtFold .lc-rtCursor{top:-3px}\n#ambar-locator .lc-rtFold .lc-rtEmpty{padding:12px 0 20px}\n#ambar-locator .lc-rtRail{padding:0 24px;box-sizing:border-box}\n#ambar-locator .lc-rtRail .lc-rtBar{padding:15px 0 0;height:64px}\n#ambar-locator .lc-rtRail .lc-rtCursor{left:0;top:2px}\n#ambar-locator .lc-rtRail .lc-rtTimes{margin-top:5px}\n#ambar-locator .lc-rtRail .lc-rtEmpty{padding:22px 0}\n#ambar-locator .lc-rtPop{\ndisplay:grid;\nplace-items:center;\nfont-family:var(--nums);\nfont-size:15px;\nline-height:20px;\nfont-weight:500;\nletter-spacing:-.01em;\npointer-events:none;\ntransform-origin:50% 100%;\n}\n#ambar-locator .lc-rtCalHead{display:flex;align-items:center;height:48px;gap:1px;color:var(--gold)}\n#ambar-locator .lc-rtCalHead strong{margin:0 auto 0 10px;color:var(--ink);font:700 18px/24px LcManrope,Manrope,sans-serif;letter-spacing:-.025em}\n#ambar-locator .lc-rtCalHead small{display:block;color:var(--sub);font:400 12px/16px LcManrope,Manrope,sans-serif;letter-spacing:0}\n#ambar-locator .lc-rtCalHead .lc-rtClose{color:var(--sub);position:relative}\n#ambar-locator .lc-rtClose::before{content:\"\";position:absolute;inset:6px;background:var(--fill);border-radius:50%}\n#ambar-locator .lc-rtWeek, #ambar-locator .lc-rtDays{display:grid;grid-template-columns:repeat(7,minmax(44px,1fr));text-align:center}\n#ambar-locator .lc-rtWeek{padding:8px 0 5px;color:var(--sub);font-size:12px;line-height:18px;font-weight:500}\n#ambar-locator .lc-rtDays{font-family:var(--nums);font-size:16px;font-weight:500}\n#ambar-locator .lc-rtDays button{height:44px;position:relative}\n#ambar-locator .lc-rtDays button span{width:37px;height:37px;border-radius:50%;display:grid;place-items:center}\n#ambar-locator .lc-rtDays button.lc-rtNow{color:var(--gold)}\n#ambar-locator .lc-rtDays button[aria-pressed=true] span{background:var(--gold);color:var(--rt-calendar-ink)}\n#ambar-locator .lc-rtDays button.lc-rtMuted{color:var(--off)}\n#ambar-locator .lc-rtDays button.lc-rtMuted[aria-pressed=true]{opacity:1}\n#ambar-locator .lc-rtDays button.lc-rtMuted[aria-pressed=true] span{background:var(--fill);color:var(--sub);box-shadow:inset 0 0 0 1px var(--line)}\n@media(hover:hover) and (pointer:fine){\n#ambar-locator .lc-rtBody button:not(:disabled):hover{background:var(--fill)}\n#ambar-locator .lc-rtBody .lc-rtDays button:not(:disabled):hover{background:transparent}\n#ambar-locator .lc-rtBody .lc-rtDays button:not(:disabled):not([aria-pressed=true]):hover span{background:var(--fill)}\n}\n#ambar-locator .lc-rtDateTools{display:flex;align-items:center}\n#ambar-locator .lc-rtDayHead .lc-rtDate.lc-rtPast{padding:0 6px}\n#ambar-locator .lc-rtDayHead .lc-rtToday{position:relative}\n#ambar-locator .lc-rtToday::before{content:\"\";position:absolute;inset:5px;border-radius:50%;background:var(--fill)}\n#ambar-locator .lc-rtDays{height:264px;grid-auto-rows:minmax(44px,1fr);align-items:center}\n#ambar-locator .lc-rtBar.lc-rtDense{padding-left:0;padding-right:0}\n#ambar-locator .lc-rtDense .lc-rtCursor{left:0}\n#ambar-locator .lc-rtStrip.lc-rtInstant i{transition:none}\n#ambar-locator .lc-rtLoad{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:14px;height:197px;color:var(--sub);font-size:15px;line-height:20px}\n#ambar-locator .lc-rtLoad.lc-rtWide, #ambar-locator .lc-rtLoad:has(+.lc-rtEmpty){height:137px}\n#ambar-locator .lc-rtLoad+.lc-rtEmpty{padding:20px 0}\n#ambar-locator .lc-rtBody button.lc-rtRetry{height:48px;padding:0 28px;color:var(--ink);background:var(--btn);font-weight:600}\n#ambar-locator .lc-rtBody .lc-rtToggle{\nwidth:100%;\nmargin-top:6px;\npadding:0 14px;\ngap:9px;\nfont:650 15px/20px LcManrope,Manrope,sans-serif;\nletter-spacing:-.018em;\n}\n#ambar-locator .lc-rtToggle[aria-expanded=false]{background:var(--fill)}\n#ambar-locator .lc-rtToggle span{margin-left:auto;color:var(--sub);font:500 14px/18px var(--nums)}\n#ambar-locator .lc-rtToggle svg{color:var(--gold)}\n#ambar-locator .lc-rtToggle svg:last-child{transform:rotate(90deg)}\n#ambar-locator .lc-rtToggle[aria-expanded=true] svg:last-child{transform:rotate(-90deg)}\n#ambar-locator .lc-rtIntervals{\n--rt-row:46px;\nposition:relative;\nmargin:0;\npadding:0;\nlist-style:none;\nmax-height:calc(var(--rt-row) * var(--rt-rows));\noverflow:auto;\noverscroll-behavior:contain;\ntouch-action:pan-y;\nscroll-snap-type:y proximity;\nscrollbar-width:thin;\nscrollbar-color:var(--off) transparent;\nbackground:var(--fill);\nborder-radius:20px;\n}\n#ambar-locator .lc-rtIntervals li{scroll-snap-align:start}\n#ambar-locator .lc-rtIntervals button{\nwidth:100%;\nmin-height:var(--rt-row);\ndisplay:grid;\ngrid-template-columns:94px 10px 1fr auto;\ngap:10px;\npadding:0 14px;\ntext-align:left;\nborder-radius:14px;\ntouch-action:pan-y;\nfont:500 14px/19px var(--nums);\nletter-spacing:-.01em;\n}\n#ambar-locator .lc-rtIntervals strong{font:650 14px/19px LcManrope,Manrope,sans-serif;overflow-wrap:anywhere}\n#ambar-locator .lc-rtIntervals .lc-rtDuration{color:var(--sub);white-space:nowrap;font-size:13px}\n#ambar-locator .lc-rtIntervals i{\nposition:relative;\nwidth:10px;\nheight:10px;\nborder-radius:50%;\nbox-shadow:inset 0 0 0 1px var(--line);\n}\n#ambar-locator .lc-rtIntervals li+li i::before{\ncontent:\"\";\nposition:absolute;\nwidth:1px;\nheight:calc(var(--rt-row) - 16px);\nbottom:13px;\nleft:50%;\nbackground:var(--line);\n}\n#ambar-locator .lc-rtBody .lc-rtIntervals button[aria-pressed=true]{\nbackground:color-mix(in srgb,var(--gold) 13%,transparent);\nbox-shadow:inset 0 0 0 1px color-mix(in srgb,var(--gold) 35%,transparent);\n}\n#ambar-locator .lc-rtIntervals [aria-pressed=true] :is(.lc-rtPeriod,.lc-rtDuration){color:var(--gold)}\n#ambar-locator .lc-narrow .lc-rtIntervals button{padding-inline:11px;gap:8px;grid-template-columns:88px 10px 1fr auto}\n#ambar-locator .lc-phone{--ink:var(--text);--green:var(--ok);--red:var(--bad);--t:1;--ease:cubic-bezier(.2,.8,.2,1);--pad:20px;--tray:#292634;--warn-bg:#2A1318;--warn-txt:#F0776C;--active:#edd39d;--active-ink:#36280d;--cover:#0b0a10;--dim:#bfb9cb}\n#ambar-locator .lc-phone[data-theme=light]{--tray:#faf8f4;--warn-bg:#F6DFDA;--warn-txt:#A8322A;--active:#73531c;--active-ink:#fff;--cover:#f3f0ed;--dim:#524e5a}\n#ambar-locator .lc-telegram{position:absolute;inset:0 0 auto;height:var(--ceiling);pointer-events:none;background:linear-gradient(#05040b80,#05040b38 62%,transparent)}\n#ambar-locator .lc-stage :is(button,input){touch-action:manipulation}\n#ambar-locator .lc-round,#ambar-locator .lc-tools,#ambar-locator .lc-signal{top:var(--ceiling);z-index:3}\n#ambar-locator .lc-round,#ambar-locator .lc-tools{transition:transform calc(260ms * var(--t)) var(--ease);transform:scale(var(--control-scale,1));touch-action:none}\n#ambar-locator .lc-round{width:48px;height:48px;display:grid;place-items:center;left:16px}\n#ambar-locator .lc-tools{right:16px;width:48px;height:97px;transform-origin:center}\n#ambar-locator .lc-tools.lc-expanded,#ambar-locator .lc-signal,#ambar-locator .lc-rail,#ambar-locator .lc-pop{--a:var(--sheet-a);--br:var(--sheet-br)}\n#ambar-locator .lc-tool-icons{position:absolute;right:0;top:0;width:48px;display:flex;flex-direction:column;align-items:center}\n#ambar-locator .lc-tool-icons button{width:48px;height:48px;display:grid;place-items:center;border-radius:24px}\n#ambar-locator .lc-tool-icons i{width:22px;height:1px;background:var(--line)}\n#ambar-locator .lc-menu{position:absolute;right:6px;top:6px;width:166px}\n#ambar-locator .lc-menu button{border-radius:20px;font-size:15px;font-weight:650;display:flex;align-items:center;justify-content:space-between;width:100%;height:46px;padding:0 13px}\n#ambar-locator .lc-menu button[aria-pressed=true]{background:var(--fill)}\n#ambar-locator .lc-menu button:active{background:var(--thumb)}\n#ambar-locator .lc-glass.lc-press{transform:scale(1.06);transition-duration:calc(.12s * var(--t));background:radial-gradient(38px 38px at var(--mx,60%) var(--my,40%),rgb(var(--hi)/.55),rgb(var(--hi)/.08) 80%),rgb(var(--tint)/.34)}\n#ambar-locator .lc-signal{left:50%;transform:translateX(-50%);white-space:nowrap;margin-top:3px;padding:0 16px;font-size:14px;font-weight:650;line-height:42px}\n#ambar-locator .lc-tablet .lc-signal{left:calc(50% + 174px)}\n#ambar-locator .lc-panel{position:absolute;z-index:4;touch-action:none}\n#ambar-locator .lc-skin{inset:0;border-radius:inherit;--blur:26px;--a:var(--pane-a,var(--sheet-a));--br:var(--sheet-br);pointer-events:none}\n#ambar-locator .lc-content{position:absolute;inset:0;border-radius:inherit;overflow:hidden}\n#ambar-locator .lc-inner{position:absolute;display:flex;flex-direction:column;inset:0 var(--inside) var(--base);min-height:0}\n#ambar-locator .lc-grip{position:relative;display:flex;align-items:center;flex:none;min-height:62px;padding:22px 10px 10px;cursor:grab;gap:12px;touch-action:none}\n#ambar-locator .lc-grip:active{cursor:grabbing}\n#ambar-locator .lc-grab{position:absolute;top:8px;left:50%;margin-left:-18px;width:36px;height:5px;border-radius:3px;background:var(--off);opacity:.73}\n#ambar-locator .lc-tablet .lc-grip{padding:14px 0;cursor:auto;min-height:72px;margin-left:-6px}\n#ambar-locator .lc-tablet .lc-grab{display:none}\n#ambar-locator #padBack{width:44px;height:44px;border-radius:50%;display:grid;place-items:center;background:var(--btn);flex:none}\n#ambar-locator .lc-heading{min-width:0}\n#ambar-locator .lc-title{display:flex;align-items:center;flex-wrap:wrap;font:700 24px/30px LcManrope,Manrope,sans-serif;letter-spacing:-.03em;gap:5px 9px;overflow-wrap:anywhere}\n#ambar-locator .lc-caption{color:var(--sub);font:500 14px/19px LcManrope,Manrope,sans-serif;letter-spacing:-.018em;margin:2px 0 3px}\n#ambar-locator .lc-list{min-height:0;flex:1;display:flex;flex-direction:column;position:relative}\n#ambar-locator .lc-scroll{overflow:auto;scrollbar-width:none;overscroll-behavior:contain;touch-action:none;flex:1;min-height:0;outline:none}\n#ambar-locator .lc-scroll::-webkit-scrollbar{display:none}\n#ambar-locator .lc-scroll.lc-above{--fade:14px}\n#ambar-locator .lc-scroll.lc-below{--endfade:14px}\n#ambar-locator .lc-scroll{-webkit-mask-image:linear-gradient(transparent,#000 var(--fade,0px),#000 calc(100% - var(--endfade,0px)),transparent);mask-image:linear-gradient(transparent,#000 var(--fade,0px),#000 calc(100% - var(--endfade,0px)),transparent)}\n#ambar-locator #groups{padding-bottom:2px}\n#ambar-locator .lc-card{border-radius:24px;background:var(--fill);overflow:hidden}\n#ambar-locator .lc-card+.lc-card{margin-top:8px}\n#ambar-locator .lc-head{display:flex;align-items:center;justify-content:space-between;padding:10px 14px;min-height:44px;font:500 12.5px/18px LcManrope,Manrope,sans-serif;color:var(--sub)}\n#ambar-locator .lc-group-name{display:inline-flex;align-items:center;gap:9px;color:var(--text);font-size:13px;font-weight:600}\n#ambar-locator .lc-code{font:500 13px/18px var(--nums);color:var(--text);padding:3px 8px;border-radius:9px;background:var(--fill);display:inline-flex}\n#ambar-locator .lc-row{display:flex;align-items:center;text-align:left;width:100%;gap:12px;padding:10px 14px;border-top:1px solid var(--line);min-height:60px;touch-action:none;transition:background .12s}\n#ambar-locator .lc-row:active{background:var(--fill)}\n#ambar-locator .lc-dot{flex:none;display:inline-block;width:10px;height:10px;margin:0 6px;border-radius:50%;background:var(--ok);box-shadow:0 0 0 4px color-mix(in srgb,var(--ok) 24%,transparent);transition:background calc(.4s * var(--t)),box-shadow calc(.4s * var(--t))}\n#ambar-locator .lc-dot.lc-off{background:transparent;box-shadow:inset 0 0 0 2px var(--off)}\n#ambar-locator .lc-line{flex:1;min-width:0;display:block}\n#ambar-locator .lc-who{display:flex;gap:3px 7px;align-items:center;flex-wrap:wrap;font:650 16px/21px LcManrope,Manrope,sans-serif;letter-spacing:-.014em;overflow-wrap:anywhere}\n#ambar-locator .lc-dim{color:var(--dim)}\n#ambar-locator .lc-sub{display:block;font:450 13px/18px LcManrope,Manrope,sans-serif;letter-spacing:-.012em;color:var(--sub);text-wrap:pretty}\n#ambar-locator .lc-live{color:var(--ok);font-weight:650}\n#ambar-locator .lc-count{display:block;flex:none;min-width:38px;font:500 21px/22px var(--nums);text-align:right}\n#ambar-locator .lc-count small{display:block;font:500 11.5px/15px LcManrope,Manrope,sans-serif;color:var(--sub)}\n#ambar-locator .lc-gold{color:var(--gold)}\n#ambar-locator .lc-tag{display:inline-flex;align-items:center;gap:4px;height:22px;padding:0 7px 0 5px;background:var(--warn-bg);color:var(--warn-txt);font:600 11.5px/22px LcManrope,Manrope,sans-serif;letter-spacing:-.01em;border-radius:8px;white-space:nowrap}\n#ambar-locator .lc-seg{position:relative;display:flex;flex:none;height:48px;margin-top:10px;padding:4px;border-radius:24px;background:var(--fill);touch-action:none}\n#ambar-locator .lc-seg button{position:relative;flex:1;font:650 13.5px/18px LcManrope,Manrope,sans-serif;color:var(--sub);white-space:nowrap;touch-action:none;margin:-2px 0;border-radius:22px;letter-spacing:-.025em}\n#ambar-locator .lc-seg button[aria-selected=true]{color:var(--text)}\n#ambar-locator .lc-seg b{font:500 13.5px/18px var(--nums);color:var(--gold)}\n#ambar-locator .lc-thumb{position:absolute;left:4px;top:4px;bottom:4px;width:calc((100% - 8px)/3);border-radius:20px;background:var(--thumb);box-shadow:inset 0 1px 0 rgb(var(--hi)/.34),0 2px 8px rgb(0 0 0/.18)}\n#ambar-locator .lc-three{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));padding:4px 0 14px}\n#ambar-locator .lc-three.lc-one{grid-template-columns:1fr}\n#ambar-locator .lc-three div{padding:0 14px}\n#ambar-locator .lc-three div+div{border-left:1px solid var(--line)}\n#ambar-locator .lc-three b{display:block;font:500 26px/30px var(--nums);letter-spacing:-.025em;white-space:nowrap}\n#ambar-locator .lc-three b.lc-word{font:650 21px/30px LcManrope,Manrope,sans-serif}\n#ambar-locator .lc-three span{display:block;font:500 12.5px/18px LcManrope,Manrope,sans-serif;color:var(--sub)}\n#ambar-locator .lc-summary{padding:12px 0;margin-bottom:8px;border-radius:24px;background:var(--fill)}\n#ambar-locator .lc-person{flex:none}\n#ambar-locator .lc-person .lc-three div{padding-left:16px}\n#ambar-locator .lc-status{display:flex;align-items:flex-start;gap:8px;padding:13px 15px 12px}\n#ambar-locator .lc-status .lc-dot{margin-top:7px}\n#ambar-locator .lc-state{font:700 18px/23px LcManrope,Manrope,sans-serif;letter-spacing:-.025em}\n#ambar-locator .lc-status .lc-sub{margin-top:2px}\n#ambar-locator .lc-btn{display:grid;place-items:center;height:48px;border-radius:24px;font:650 15px/20px LcManrope,Manrope,sans-serif;letter-spacing:-.014em;color:var(--text);background:var(--btn)}\n#ambar-locator .lc-btn.lc-danger{color:#FFF;background:var(--danger)}\n#ambar-locator .lc-btn[aria-pressed=true]{background:var(--active);color:var(--active-ink)}\n#ambar-locator .lc-two{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}\n#ambar-locator :is(.lc-btn,.lc-solid,#padBack){transition:transform calc(.24s * var(--t)) var(--ease),background calc(.24s * var(--t)),color calc(.24s * var(--t))}\n#ambar-locator :is(.lc-btn,.lc-solid,#padBack):active{transform:scale(.97);transition-duration:.07s}\n#ambar-locator .lc-rail{position:absolute;left:412px;right:16px;bottom:var(--floor);height:64px;--r:32px;--blur:22px}\n#ambar-locator .lc-pop{position:absolute;z-index:6;width:64px;height:36px;--r:18px;pointer-events:none}\n#ambar-locator .lc-notice{position:absolute;z-index:7;bottom:calc(100% - var(--current-y) + 16px);left:50%;transform:translateX(-50%);font:600 14px/20px LcManrope,Manrope,sans-serif;background:var(--tray);padding:11px 18px;border-radius:24px;box-shadow:var(--shadow);white-space:nowrap;pointer-events:none}\n#ambar-locator .lc-tablet .lc-notice{bottom:calc(var(--floor) + 26px);left:calc(50% + 180px)}\n#ambar-locator .lc-empty{display:flex;min-height:140px;padding:24px 12px;align-items:center;justify-content:center;text-align:center;color:var(--sub);font-size:15px}\n#ambar-locator .lc-error{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;height:100%;min-height:169px}\n#ambar-locator .lc-error svg{color:var(--bad)}\n#ambar-locator .lc-error strong{font:650 18px/23px LcManrope,Manrope,sans-serif}\n#ambar-locator .lc-error button{width:174px}\n#ambar-locator .lc-skeleton{display:block;height:13px;border-radius:7px;width:62%;background:var(--line)}\n#ambar-locator .lc-skeleton+.lc-skeleton{width:89%;margin-top:9px}\n#ambar-locator .lc-ghost{position:absolute;pointer-events:none;z-index:6;white-space:nowrap;transform-origin:0 0}\n#ambar-locator .lc-narrow .lc-three div{padding:0 10px}\n#ambar-locator .lc-narrow .lc-row{padding-inline:11px;gap:8px}\n#ambar-locator .lc-narrow .lc-seg button{font-size:12.5px}\n#ambar-locator .lc-narrow .lc-three b.lc-word{font-size:19px}\n#ambar-locator .lc-narrow .lc-status{padding-inline:12px}\n#ambar-locator .lc-narrow .lc-head{padding-inline:11px}\n#ambar-locator .lc-reduced :is(button,.lc-tools,.lc-thumb,.lc-dot){transition:none!important}\n#ambar-locator .lc-reduced :is(.lc-btn,.lc-solid,#padBack):active,#ambar-locator .lc-reduced .lc-glass.lc-press{transform:none}\n@media(hover:hover) and (pointer:fine){#ambar-locator .lc-row:hover,#ambar-locator .lc-menu button:hover{background:var(--fill)}#ambar-locator :is(.lc-btn,.lc-round,.lc-tools,#padBack):hover{filter:brightness(1.065)}}\n#ambar-locator.is-lite .lc-glass,#ambar-locator .is-lite .lc-glass{-webkit-backdrop-filter:none!important;backdrop-filter:none!important;background:rgb(var(--tint)/.94)}\n@media(prefers-reduced-transparency:reduce){#ambar-locator .lc-glass{-webkit-backdrop-filter:none!important;backdrop-filter:none!important;background:rgb(var(--tint)/.98)!important}}\n@media(prefers-contrast:more){#ambar-locator .lc-glass{--a:.96!important;--sheet-a:.96!important}}\n#ambar-locator .lc-empty.lc-offline-label{min-height:44px;padding:8px 0 14px;font-size:14px}\n#ambar-locator .lc-person{transition:opacity calc(.16s * var(--t))}\n#ambar-locator .lc-small-shift{color:var(--gold);font-size:13px;font-weight:600;display:block}\n#ambar-locator .lc-list:has(.lc-seg:not([hidden])) .lc-scroll{margin-bottom:58px}\n#ambar-locator .lc-seg{position:absolute;bottom:0;left:0;right:0}\n#ambar-locator .lc-grip .lc-title{gap:4px 9px}\n#ambar-locator .lc-phone:not(.lc-tablet) .lc-grip:has(+.lc-list:not([hidden])){min-height:60px;padding-bottom:8px}\n#ambar-locator .lc-head,#ambar-locator .lc-sub,#ambar-locator .lc-count small{font-weight:500}\n#ambar-locator .lc-row .lc-sub{line-height:18px}\n#ambar-locator .lc-stage .lc-seg button{margin:0}\n#ambar-locator .lc-stage .lc-seg button::before{content:\"\";position:absolute;inset:-2px 0}\n#ambar-locator .lc-rtLoad{min-width:0}\n#ambar-locator .lc-wash{position:absolute;inset:0;pointer-events:none;border-radius:inherit;overflow:hidden}\n#ambar-locator .lc-wash canvas{display:block;position:absolute;inset:0 auto auto 0;filter:none}\n#ambar-locator .lc-wash:not([hidden])+.lc-skin{backdrop-filter:none;-webkit-backdrop-filter:none}\n@media(prefers-reduced-transparency:reduce){#ambar-locator .lc-wash{display:none}}\n#ambar-locator .lc-seg b{display:inline-block}\n#ambar-locator .lc-phone{--asked:#ffe1a0;--asked-ink:#422911}\n#ambar-locator .lc-grip{gap:9px}\n#ambar-locator .lc-heading{flex:1}\n#ambar-locator .lc-focus{max-width:100%;overflow-wrap:anywhere}\n#ambar-locator .lc-grip .lc-title{gap:4px 7px}\n#ambar-locator .lc-grip:has(.lc-modes:not([hidden])) .lc-title{font-size:22px;line-height:28px}\n#ambar-locator .lc-modes{display:flex;align-items:center;gap:7px;flex:none;align-self:flex-start;margin-top:0}\n#ambar-locator .lc-tablet .lc-modes{margin-top:5px}\n#ambar-locator .lc-modes button{min-width:50px;position:relative;display:flex;align-items:center;justify-content:center;gap:5px;height:32px;padding:0 10px;border-radius:20px;font:700 12px/16px LcManrope,Manrope,sans-serif;letter-spacing:-.02em;color:var(--warn-txt);background:var(--warn-bg);box-shadow:inset 0 0 0 1px #fff1;transition:transform calc(.2s * var(--t)) var(--ease)}\n#ambar-locator .lc-modes button::before{content:\"\";position:absolute;inset:-6px 0}\n#ambar-locator .lc-modes b{font:600 15px/18px var(--nums)}\n#ambar-locator .lc-modes.lc-mini span{display:none}\n#ambar-locator .lc-modes button[aria-pressed=true]{outline:1.5px solid var(--ink);outline-offset:1.5px}\n#ambar-locator #modeExits{color:var(--asked-ink);background:var(--asked);box-shadow:inset 0 0 0 1px #54310619}\n#ambar-locator .lc-filter{display:flex;align-items:center;justify-content:space-between;font:600 15px/20px LcManrope,Manrope,sans-serif;min-height:44px;padding-left:11px;flex:none}\n#ambar-locator .lc-filter button{width:44px;height:44px;display:grid;place-items:center;position:relative}\n#ambar-locator .lc-filter button::before{content:\"\";position:absolute;inset:8px;border-radius:50%;background:var(--fill)}\n#ambar-locator .lc-row[aria-current=true]{background:color-mix(in srgb,var(--gold) 13%,transparent)}\n#ambar-locator .lc-row[aria-current=true] .lc-focus{color:var(--gold)}\n#ambar-locator .lc-inspect #listBody{padding-top:12px}\n#ambar-locator .lc-inspect #summary .lc-summary{background:none;display:flex;padding:3px 4px 10px;justify-content:space-between;border-radius:0;margin:0}\n#ambar-locator .lc-inspect #summary .lc-summary div{display:flex;flex-direction:row-reverse;align-items:baseline;gap:5px;border:none;padding:0}\n#ambar-locator .lc-inspect #summary .lc-summary b{font-size:16px;line-height:20px}\n#ambar-locator .lc-inspect #summary .lc-summary span{font-size:13px}\n#ambar-locator .lc-inspect #summary .lc-summary span:first-letter{text-transform:uppercase}\n#ambar-locator #detail{flex:none;min-height:0}\n#ambar-locator .lc-tablet #detail{overflow:hidden}\n#ambar-locator .lc-tablet #routeBody{padding-bottom:0}\n#ambar-locator .lc-tablet #scroll{flex:1 1 0}\n#ambar-locator .lc-tablet .lc-grip{gap:11px}\n#ambar-locator .lc-phone:not(.lc-tablet) .lc-grip:has(~.lc-list:not([hidden])){min-height:60px;padding-bottom:8px}\n#ambar-locator .lc-phone:not(.lc-tablet) .lc-grip:has(~.lc-list:not([hidden])) .lc-modes{margin-block:-1px}\n#ambar-locator .lc-caption{font-size:13.5px;color:var(--sub)}\n#ambar-locator .lc-modes button:active,#ambar-locator .lc-districts button:active{transform:scale(.94)}\n#ambar-locator .lc-wash canvas{filter:none;image-rendering:auto;will-change:transform}\n#ambar-locator .lc-wash:not([hidden])+.lc-skin{-webkit-backdrop-filter:none;backdrop-filter:none}\n#ambar-locator #personBody .lc-card{border-radius:23px;background:linear-gradient(115deg,rgb(var(--hi)/.045),transparent 72%),var(--fill);box-shadow:inset 0 0 0 1px rgb(var(--hi)/.05)}\n#ambar-locator .lc-status{padding:15px 16px 13px;gap:9px;align-items:flex-start}\n#ambar-locator .lc-status .lc-dot{margin:6px 4px 0 5px}\n#ambar-locator .lc-status .lc-sub{margin-top:3px}\n#ambar-locator .lc-status .lc-state{font-size:17px}\n#ambar-locator #personBody .lc-three{padding:3px 0 15px;align-items:stretch}\n#ambar-locator #personBody .lc-three>div{display:flex;flex-direction:column;justify-content:space-between;padding:0 14px;position:relative;border:0}\n#ambar-locator #personBody .lc-three>div+div:before{content:\"\";position:absolute;left:0;top:3px;bottom:2px;width:1px;background:var(--line)}\n#ambar-locator #personBody .lc-three b{line-height:31px}\n#ambar-locator #personBody .lc-three span{display:flex;align-items:center;gap:4px;font:550 12.5px/17px LcManrope,Manrope,sans-serif;margin-top:3px}\n#ambar-locator .lc-actions{display:flex;flex-direction:column;gap:8px;margin-top:8px}\n#ambar-locator #personBody .lc-btn{display:flex;gap:8px;align-items:center;justify-content:center}\n#ambar-locator #shiftTimes{color:var(--gold);background:var(--fill);border:1px solid color-mix(in srgb,var(--gold) 22%,transparent)}\n#ambar-locator .lc-tablet #personBody .lc-btn{height:45px;font-size:14px}\n#ambar-locator .lc-tablet #personBody .lc-status{padding:13px 15px}\n#ambar-locator .lc-tablet #personBody .lc-three{padding-bottom:12px}\n#ambar-locator .lc-tablet #personBody .lc-three b{line-height:28px}\n#ambar-locator #mapRail{z-index:2;overflow:hidden}\n#ambar-locator .lc-rail.lc-zones{width:min(440px,calc(100% - 428px));left:calc(50% + 198px - min(220px, (100% - 428px)/2));right:auto;height:56px;--r:28px}\n#ambar-locator .lc-districts{position:relative;display:flex;align-items:center;justify-content:center;padding:6px;height:100%}\n#ambar-locator .lc-districts button{position:relative;height:44px;flex:1;display:grid;place-items:center;letter-spacing:-.02em;font:550 16px/18px var(--nums);color:var(--ink);border-radius:22px;transition:color calc(.24s * var(--t))}\n#ambar-locator .lc-districts button:first-of-type{font:650 15px/18px LcManrope,Manrope,sans-serif}\n#ambar-locator .lc-districts i{position:absolute;pointer-events:none;left:6px;top:6px;width:calc((100% - 12px)/var(--areas));border-radius:22px;background:var(--active);box-shadow:0 1px 5px #0907192a,inset 0 1px 1px #fff5;height:44px;transition:transform calc(.38s * var(--t)) var(--ease)}\n#ambar-locator .lc-districts button[aria-pressed=true]{color:var(--active-ink)}\n#ambar-locator .lc-reduced .lc-districts i{transition:none}\n#ambar-locator .lc-reduced :is(.lc-modes,.lc-districts) button:active{transform:none}\n#ambar-locator .lc-identity{font:500 13px/18px var(--nums);background:var(--fill);display:inline-block;padding:1px 6px;border-radius:6px;color:var(--ink);margin-right:3px}\n#ambar-locator #personBody .lc-three span svg{opacity:.82}\n#ambar-locator #personBody .lc-card{position:relative}\n#ambar-locator .lc-tablet #personBody .lc-two{margin-top:10px}\n#ambar-locator .lc-phone:not(.lc-tablet) #routeBody:has(.lc-rtIntervals) .lc-rtBar{padding-top:12px;height:53px}\n#ambar-locator .lc-phone:not(.lc-tablet) #routeBody:has(.lc-rtIntervals) .lc-rtDayHead{margin-bottom:5px}\n#ambar-locator .lc-phone:not(.lc-tablet) #routeBody:has(.lc-rtIntervals){padding-bottom:20px}\n#ambar-locator .lc-narrow #personBody .lc-three>div{padding-inline:10px}\n#ambar-locator #personBody .lc-two:has(#shiftTimes){grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}\n#ambar-locator #personBody .lc-two:has(#shiftTimes) button{font-size:13px;flex-direction:column;gap:3px;line-height:16px;height:53px;border-radius:20px}\n#ambar-locator #personBody .lc-two:has(#shiftTimes) svg{width:17px;height:17px}\n#ambar-locator .lc-narrow #personBody .lc-two:has(#shiftTimes) button{font-size:12px}\n#ambar-locator .lc-tablet .lc-inspect .lc-status .lc-sub{max-width:100%}\n#ambar-locator .lc-status>div{min-width:0;flex:1}\n#ambar-locator .lc-state{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px 8px}\n#ambar-locator .lc-grip:has(.lc-modes:not([hidden])) .lc-caption{margin-top:5px;margin-right:-95px}\n#ambar-locator .lc-grip:has(#modeExits[hidden]) .lc-caption{margin-right:0}\n#ambar-locator .lc-grip .lc-caption{white-space:normal}\n#ambar-locator .lc-three.lc-pair{grid-template-columns:1fr 1fr}\n#ambar-locator .lc-actions:empty{display:none}\n#ambar-locator .lc-actions{margin-top:12px}\n#ambar-locator .lc-mode-time{padding:1px 5px 2px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:3px;font-size:14px;font-weight:700}\n#ambar-locator .lc-mode-time small{font-size:12px;color:var(--sub)}\n#ambar-locator .lc-decisions{display:grid;grid-template-columns:1fr 1fr;gap:10px}\n#ambar-locator .lc-decisions button{border-radius:17px;background:var(--btn);height:46px;font-size:15px;font-weight:700;border:1px solid var(--line);transition:transform calc(.19s * var(--t))}\n#ambar-locator .lc-decisions [data-decision=lift]{background:linear-gradient(115deg,#c9a96e,#e8c98a);color:#1a1408}\n#ambar-locator [data-theme=light] .lc-decisions [data-decision=lift]{background:linear-gradient(115deg,#c9a96e,#b08d4f)}\n#ambar-locator .lc-decisions button:is(:enabled:active,.lc-sending){transform:scale(.97)}\n#ambar-locator .lc-decisions button:disabled{opacity:1;cursor:default}\n#ambar-locator #modeResult{padding:5px 9px;text-align:center;min-height:52px;display:flex;align-items:center;justify-content:center;gap:8px;background:var(--fill);border-radius:18px;font-size:14px}\n#ambar-locator #modeError{color:var(--warn-txt);font-weight:700;font-size:13px;padding:0 5px}\n#ambar-locator .lc-slide{position:relative;touch-action:none;overflow:hidden;border-radius:28px;display:flex;align-items:center;justify-content:center;cursor:grab;height:52px;isolation:isolate;font-size:15px;font-weight:750;background:var(--warn-bg);color:var(--warn-txt);padding-left:22px}\n#ambar-locator .lc-slide.lc-out{background:var(--btn);color:var(--text)}\n#ambar-locator .lc-slide.lc-tracking{cursor:grabbing}\n#ambar-locator .lc-slide .lc-knob{position:absolute;top:5px;bottom:5px;left:5px;aspect-ratio:1;border-radius:50%;display:grid;place-items:center;background:var(--warn-txt);color:var(--warn-bg)}\n#ambar-locator .lc-slide .lc-progress{position:absolute;inset:0;background:var(--warn-txt);border-radius:inherit;z-index:-1;opacity:.27}\n#ambar-locator .lc-slide[data-moved=\"0\"] .lc-progress{opacity:0}\n#ambar-locator .lc-tiles{position:absolute;inset:0;width:100%;height:100%;display:block}\n#ambar-locator [data-theme=dark] .lc-tiles-scheme{filter:invert(1) hue-rotate(180deg) saturate(.55) brightness(1.35) contrast(.82)}\n#ambar-locator [data-theme=light] .lc-tiles-scheme{filter:saturate(.6) brightness(1.03) contrast(.94)}\n#ambar-locator .lc-tiles-satellite{filter:brightness(.92) contrast(1.04)}\n#ambar-locator .lc-btn[aria-busy=true]{opacity:.55}\n#ambar-locator .lc-tablet .lc-status .lc-skeleton,#ambar-locator .lc-status .lc-skeleton{margin:5px 0}\n#ambar-locator :is(.lc-phone,.lc-panel):focus{outline:none}\n#ambar-locator :is(.lc-map,.lc-scroll):focus-visible{outline:2px solid var(--gold);outline-offset:-3px}\n#ambar-locator [data-theme=dark] .lc-seg button[aria-selected=true] b{color:#FFEDC8}";
const LOCATOR_HTML="<main id=\"ambar-locator\"><div id=\"phone\" class=\"lc-phone\" data-theme=\"dark\" data-map=\"scheme\" role=\"dialog\" aria-modal=\"true\" aria-label=\"Локатор\" tabindex=\"-1\"><div id=\"stage\" class=\"lc-stage\"><div id=\"geography\" class=\"lc-map\"></div><div class=\"lc-telegram\"></div><div id=\"mapRail\" class=\"lc-glass lc-rail\" hidden><div id=\"districts\" class=\"lc-districts\" role=\"group\" aria-label=\"Районы\"></div><div id=\"dayRail\" hidden></div></div><button id=\"back\" class=\"lc-glass lc-round\" aria-label=\"Назад\"></button><div id=\"signal\" class=\"lc-glass lc-signal\" role=\"status\" hidden></div><div id=\"tools\" class=\"lc-glass lc-tools\"><div class=\"lc-tool-icons\" id=\"toolIcons\"><button id=\"fit\" aria-label=\"Показать всех\"></button><i></i><button id=\"layers\" aria-label=\"Сменить карту\" aria-expanded=\"false\"></button></div><div class=\"lc-menu\" id=\"mapMenu\" hidden><button data-layer=\"0\">Схема</button><button data-layer=\"1\">Спутник</button></div></div><div id=\"panel\" class=\"lc-panel\" role=\"region\" aria-labelledby=\"heading\" tabindex=\"-1\"><div id=\"wash\" class=\"lc-wash\" aria-hidden=\"true\" hidden><canvas></canvas></div><div id=\"paneSkin\" class=\"lc-glass lc-skin\"></div><section id=\"paneContent\" class=\"lc-content\"><div id=\"inner\" class=\"lc-inner\"><header class=\"lc-grip\" id=\"grip\" role=\"group\" aria-label=\"Высота шторки\"><span class=\"lc-grab\"></span><button id=\"padBack\" aria-label=\"Назад\"></button><div class=\"lc-heading\" id=\"heading\"></div><div class=\"lc-modes\" id=\"modeCounts\" hidden aria-live=\"polite\" aria-atomic=\"true\"><button id=\"modeActive\" data-mode=\"hidden\" hidden></button><button id=\"modeExits\" data-mode=\"requests\" hidden></button></div></header><div id=\"detail\"><div id=\"personBody\" class=\"lc-person\"><div id=\"personFacts\"></div><div id=\"personTools\"></div><div class=\"lc-actions\" id=\"modeActions\"></div></div><div id=\"routeBody\"></div></div><div id=\"listBody\" class=\"lc-list\"><div class=\"lc-filter\" id=\"filterBar\" hidden><span></span><button id=\"clearMode\" aria-label=\"Сбросить фильтр\"></button></div><div id=\"summary\"></div><div class=\"lc-scroll\" id=\"scroll\" tabindex=\"0\"><div id=\"groups\"></div></div><div class=\"lc-seg\" id=\"tabs\" role=\"tablist\"><i class=\"lc-thumb\" id=\"thumb\"></i><button role=\"tab\"></button><button role=\"tab\"></button><button role=\"tab\"></button></div></div></div></section></div><div id=\"timePop\" class=\"lc-glass lc-pop\" hidden></div><div id=\"notice\" class=\"lc-notice\" hidden role=\"status\"></div></div></div></main>";
const LOCATOR_FONTS="@font-face{font-family:LcManrope;font-weight:200 800;font-display:swap;src:url(/vendor/fonts/xn7gYHE41ni1AdIRggqxSvfedN62Zw.woff2) format('woff2');unicode-range:U+0460-052F, U+1C80-1C8A, U+20B4, U+2DE0-2DFF, U+A640-A69F, U+FE2E-FE2F}\n@font-face{font-family:LcManrope;font-weight:200 800;font-display:swap;src:url(/vendor/fonts/xn7gYHE41ni1AdIRggOxSvfedN62Zw.woff2) format('woff2');unicode-range:U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116}\n@font-face{font-family:LcManrope;font-weight:200 800;font-display:swap;src:url(/vendor/fonts/xn7gYHE41ni1AdIRggmxSvfedN62Zw.woff2) format('woff2');unicode-range:U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF}\n@font-face{font-family:LcManrope;font-weight:200 800;font-display:swap;src:url(/vendor/fonts/xn7gYHE41ni1AdIRggexSvfedN4.woff2) format('woff2');unicode-range:U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD}\n@font-face{font-family:LcGrotesk;font-weight:300 700;font-display:swap;src:url(/vendor/fonts/V8mDoQDjQSkFtoMM3T6r8E7mPb54C_k3HqUtEw.woff2) format('woff2');unicode-range:U+0102-0103, U+0110-0111, U+0128-0129, U+0168-0169, U+01A0-01A1, U+01AF-01B0, U+0300-0301, U+0303-0304, U+0308-0309, U+0323, U+0329, U+1EA0-1EF9, U+20AB}\n@font-face{font-family:LcGrotesk;font-weight:300 700;font-display:swap;src:url(/vendor/fonts/V8mDoQDjQSkFtoMM3T6r8E7mPb94C_k3HqUtEw.woff2) format('woff2');unicode-range:U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF}\n@font-face{font-family:LcGrotesk;font-weight:300 700;font-display:swap;src:url(/vendor/fonts/V8mDoQDjQSkFtoMM3T6r8E7mPbF4C_k3HqU.woff2) format('woff2');unicode-range:U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD}";
/* Плитки карты: схема и спутник, те же, что были в прежнем локаторе. Кадр рисуется целиком на одном холсте, края
   плиток ложатся на точки экрана — швов нет ни на каком масштабе. Пока плитка едет, на её месте увеличенная
   крупная или уменьшенные мелкие. Для стекла шторки у каждой плитки есть уменьшенная копия 32 × 32. */
const TILE=256, DEEP=15, FINEST=19;
function project15(lat,lon){
  const s=Math.sin(Math.max(-85.05,Math.min(85.05,lat))*Math.PI/180), size=TILE*2**DEEP;
  return {x:(lon+180)/360*size,y:(.5-Math.log((1+s)/(1-s))/(4*Math.PI))*size};
}
function createTiles(host,kind,changed,blind=()=>{}){
  const canvas=host.appendChild(document.createElement('canvas')),c=canvas.getContext('2d',{alpha:false});
  canvas.className='lc-tiles lc-tiles-'+kind;
  const fine=(window.devicePixelRatio||1)>1.25, land=kind==='satellite'?'#4a4a44':'#f5f5f5', FADE=160;
  const store=new Map();
  let queue=[],busy=0,tick=0,dead=false,open=false,fading=false,view=null,veil=null;
  const name=(z,x,y)=>z+'/'+x+'/'+y;
  const address=(z,x,y)=>'https://mt'+(x+y)%4+'.google.com/vt/lyrs='+(kind==='satellite'?'s':'m')+
    '&x='+x+'&y='+y+'&z='+z+(fine?'&scale=2':'');
  function picture(rec,plain){
    const img=new Image();
    if(!plain)img.crossOrigin='anonymous';
    img.decoding='async';img.src=address(rec.z,rec.x,rec.y);
    return img.decode().then(()=>img);
  }
  function shrink(img){
    let from=img;
    for(const n of [128,32]){
      const to=document.createElement('canvas');to.width=to.height=n;
      const t=to.getContext('2d',{willReadFrequently:n===32});
      t.imageSmoothingQuality='high';t.drawImage(from,0,0,n,n);from=to;
    }
    return from;
  }
  function load(rec){
    busy++;rec.state='way';
    // Сервер плиток однажды не разрешил читать точки — карта остаётся, стекло берёт обычное размытие.
    const got=open?picture(rec,true):picture(rec).catch(()=>picture(rec,true).then(img=>{open=true;blind();return img}));
    got.then(async img=>{
      const pic=window.createImageBitmap?await createImageBitmap(img).catch(()=>img):img;
      if(dead||store.get(rec.key)!==rec){pic.close?.();return}
      if(!open)rec.mini=shrink(img);
      rec.pic=pic;rec.born=performance.now();rec.state='here';changed();
    }).catch(()=>{rec.state='';rec.again=performance.now()+4000}).finally(()=>{
      busy--;
      if(!dead){pump();if(!busy&&!queue.length&&rec.state!=='here')setTimeout(()=>{if(!dead)changed()},4100)}
    });
  }
  function pump(){while(busy<8&&queue.length)load(queue.shift())}
  // Какие плитки накрывают экран при этой камере
  function grid(cam,w,h,z=Math.max(3,Math.min(FINEST,Math.round(DEEP-Math.log2(cam.k)))),pad=0){
    const unit=TILE*2**(DEEP-z),last=2**z-1,at=n=>Math.max(0,Math.min(last,Math.floor(n/unit)));
    const left=cam.x-w/2*cam.k,top=cam.y-h/2*cam.k,p=pad*unit;
    return {z,unit,left,top,x0:at(left-p),x1:at(left+w*cam.k+p),y0:at(top-p),y1:at(top+h*cam.k+p)};
  }
  function want(cam,w,h,rest){
    const need=[],t=performance.now(),mid={x:cam.x,y:cam.y};
    const add=(g,rank)=>{
      for(let y=g.y0;y<=g.y1;y++)for(let x=g.x0;x<=g.x1;x++){
        const key=name(g.z,x,y);
        let rec=store.get(key);
        if(!rec)store.set(key,rec={key,z:g.z,x,y,state:'',again:0});
        rec.used=tick;
        if(!rec.state&&t>=rec.again)
          need.push({rec,rank:rank+Math.hypot((x+.5)*g.unit-mid.x,(y+.5)*g.unit-mid.y)/(cam.k*4000)});
      }
    };
    tick++;
    const g=grid(cam,w,h);
    if(g.z>5)add(grid(cam,w,h,g.z-3),0);
    add(g,1);
    if(rest)add(grid(cam,w,h,g.z,.4),3);
    queue=[...new Map(need.sort((a,b)=>a.rank-b.rank).map(n=>[n.rec.key,n.rec])).values()];
    pump();
    if(store.size>220||rest&&store.size>120){
      const old=[...store.values()].filter(r=>r.used<tick&&r.state!=='way').sort((a,b)=>a.used-b.used);
      for(const r of old.slice(0,store.size-100)){r.pic?.close?.();store.delete(r.key)}
    }
  }
  function paint(ctx,ratio,cam,w,h,part,t){
    const g=grid(cam,w,h),{z,unit}=g,size=unit/cam.k*ratio,ox=Math.round(g.left/cam.k*ratio),oy=Math.round(g.top/cam.k*ratio);
    const px=i=>Math.round(i*size)-ox,py=i=>Math.round(i*size)-oy;
    ctx.globalAlpha=1;ctx.fillStyle=land;ctx.fillRect(0,0,Math.ceil(w*ratio),Math.ceil(h*ratio));
    const side=p=>p.width;
    // мелкие плитки прошлого масштаба — до двух уровней вглубь
    const finer=(z,x,y,X,Y,W,H,depth)=>{
      for(let j=0;j<2;j++)for(let i=0;i<2;i++){
        const rec=store.get(name(z+1,2*x+i,2*y+j)),a=X+Math.round(W*i/2),b=Y+Math.round(H*j/2),
          e=X+Math.round(W*(i+1)/2),f=Y+Math.round(H*(j+1)/2);
        if(rec?.[part])ctx.drawImage(rec[part],a,b,e-a,f-b);
        else if(depth>1)finer(z+1,2*x+i,2*y+j,a,b,e-a,f-b,depth-1);
      }
    };
    for(let y=g.y0;y<=g.y1;y++)for(let x=g.x0;x<=g.x1;x++){
      const X=px(x),Y=py(y),W=px(x+1)-X,H=py(y+1)-Y,rec=store.get(name(z,x,y)),pic=rec?.[part];
      const shown=pic?Math.min(1,(t-rec.born)/FADE):0;
      if(shown<1){
        for(let d=1;d<=8&&z-d>=0;d++){
          const up=store.get(name(z-d,x>>d,y>>d))?.[part];
          if(!up)continue;
          const n=side(up)/2**d,m=2**d-1;
          ctx.drawImage(up,(x&m)*n,(y&m)*n,n,n,X,Y,W,H);break;
        }
        if(!pic)finer(z,x,y,X,Y,W,H,2);
      }
      if(pic){
        ctx.globalAlpha=shown;ctx.drawImage(pic,X,Y,W,H);ctx.globalAlpha=1;
        if(shown<1)fading=true;
      }
    }
    return g;
  }
  const full=g=>{for(let y=g.y0;y<=g.y1;y++)for(let x=g.x0;x<=g.x1;x++)if(!store.get(name(g.z,x,y))?.pic)return false;return true};
  return {
    // mode: rest — стоим, drag — ведут пальцем, fly — перелёт: новых плиток не просим, нужные попросил prepare
    place(cam,w,h,mode){
      const ratio=Math.min(window.devicePixelRatio||1,2),W=Math.round(w*ratio),H=Math.round(h*ratio),t=performance.now();
      if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H}
      if(mode!=='fly')want(cam,w,h,mode==='rest');
      fading=false;view={cam,w,h};
      const g=paint(c,W/w,cam,w,h,'pic',t);
      if(veil&&(full(g)||t>veil.until)){
        const {ms,done}=veil;veil=null;canvas.style.opacity='';
        const show=canvas.animate([{opacity:0},{opacity:1}],{duration:ms,easing:'ease-out'});
        show.onfinish=show.oncancel=done;
      }
      if(fading)changed();
      return mode!=='fly';
    },
    prepare(cam,w,h){want(cam,w,h,false)},
    reveal(ms,done){
      veil={ms,done,until:performance.now()+1500};canvas.style.opacity='0';
      setTimeout(()=>{if(veil&&!dead)changed()},1520);
    },
    // Уменьшенная карта под стекло шторки: точки до фильтров
    wash(ctx,ratio){
      if(open||!view)return false;
      paint(ctx,ratio,view.cam,view.w,view.h,'mini',performance.now());return true;
    },
    destroy(){
      dead=true;queue=[];
      for(const r of store.values())r.pic?.close?.();
      store.clear();canvas.width=canvas.height=0;canvas.remove();
    }
  };
}
/* Пружина для всего, что ведут пальцем. Стартует с того места и с той скоростью, что есть сейчас; остановить и перенаправить можно в любом кадре.
   response — за сколько секунд доходит (это не длительность), damping: 1 — без отскока, .86 — лёгкий перелёт после броска. */
function spring({from, to, v = 0, response = .35, damping = 1, onUpdate, onRest}){
  const w = 2 * Math.PI / response;
  let x = from, last = performance.now(), raf;
  const step = now => {
    const dt = Math.min(.032,Math.max(0,now-last)/1000), n = Math.max(1, Math.ceil(dt / .004)), h = dt / n; last = now;
    for(let i = 0; i < n; i++){ v += (-w * w * (x - to) - 2 * damping * w * v) * h; x += v * h; }
    if(Math.abs(x - to) < .4 && Math.abs(v) < 20){ x = to; v = 0; onUpdate(x); onRest && onRest(); return; }
    onUpdate(x); raf = requestAnimationFrame(step);
  };
  raf = requestAnimationFrame(step);
  return {stop(){ cancelAnimationFrame(raf); return {x, v}; }, retarget(next){ to = next; }};
}
/* Куда долетел бы бросок сам (v — точек в секунду). Высоту выбираем ближайшую к этому месту, а не к месту отпускания. */
const project = (v, d = .998) => v / 1000 * d / (1 - d);
/* За крайней высотой палец идёт всё туже. */
const rubber = (over, size, k = .55) => over * size * k / (size + k * Math.abs(over));
// Одна копия на авторизованную сессию. При смене прав очистить через destroy().
const named = value => typeof value === 'string' && value.trim().length > 0
const optionalKey = value => value === null || named(value)
function checked(row) {
  if (!row || !named(row.driverId) || !Number.isSafeInteger(row.revision) || row.revision < 0 ||
      !optionalKey(row.periodId) || !optionalKey(row.requestId) || (row.requestId && !row.periodId))
    throw new TypeError('Expected a complete confirmed driver mode record')
  const {driverId, revision, periodId, requestId, canChange, canDecide, since, asked} = row
  return Object.freeze({driverId, revision, periodId, requestId, canChange:canChange === true,
    canDecide:canDecide === true, since:periodId ? since : null, asked:requestId ? asked : null})
}

function createModeState() {
  const rows = new Map(), listeners = new Set()
  let closed = false
  function read(id) { return rows.get(id) ?? null }
  function apply(records) {
    if (closed) return false
    const changes = new Map()
    for (const raw of records) {
      const row = checked(raw)
      const prev = changes.get(row.driverId) || read(row.driverId)
      if (!prev || row.revision > prev.revision) changes.set(row.driverId,row)
    }
    if (!changes.size) return false
    // Пакет публикуется после обновления всех записей.
    for (const [id,row] of changes) rows.set(id,row)
    for (const handler of listeners) handler([...changes.keys()])
    return true
  }
  function counts(authorizedDriverIds) {
    if (closed || !authorizedDriverIds) return null
    let active = 0, requests = 0
    for (const id of new Set(authorizedDriverIds)) {
      const row = read(id)
      if (!row) return null
      if (row.periodId) active++
      if (row.requestId) requests++
    }
    return {active,requests}
  }
  function subscribe(handler) {
    if (closed) throw new Error('Session closed')
    listeners.add(handler)
    return () => listeners.delete(handler)
  }
  function allows(intent) {
    const row = read(intent.driverId)
    if (!row || row.periodId !== intent.periodId || row.requestId !== intent.requestId ||
        row.revision !== intent.revision) return false
    if (row.requestId) return row.canDecide && (intent.action === 'leave' || intent.action === 'lift')
    return row.canChange && intent.action === (row.periodId ? 'lift' : 'enter')
  }
  return {read, apply, counts, subscribe, allows, destroy(){
    closed = true
    listeners.clear()
    rows.clear()
  }}
}
/*
 * Действия в карточке водителя. Состояние, права и отправка принадлежат хосту.
 * read() возвращает подтверждённую запись или null, если состояние неизвестно.
 * submit(intent, {reject}) вызывает reject только при подтверждённом отказе.
 * После подтверждения или смены версии хост вызывает destroy и обновляет вид.
 * pending — уже отправленное действие: карточку закрыли и открыли, пока ответ в пути; failed — в нём отказано.
 */
const locatorModePath='<path d="M3 6h18v6h-6v6H9v-6H3z"/><path d="M9 6v6h6V6"/>'
function bindLocatorMode(host,{read,submit,haptic=()=>{},reduce=false,resize=()=>{},pending='',failed=false}){
 const bound={...read()}, asked=bound.requestId!=null, inMode=bound.periodId!=null
 const disabled={destroy(){}}
 host.replaceChildren();host.removeAttribute('aria-busy')
 const allowed=r=>r&&(asked?r.canDecide:r.canChange)===true
 if(!allowed(bound)||bound.driverId==null||bound.revision==null||
    bound.periodId===undefined||bound.requestId===undefined||asked&&!inMode)return disabled
 const controller=new AbortController(), options={signal:controller.signal}
 const on=(el,event,handler,extra)=>el.addEventListener(event,handler,{...options,...extra})
 const owned=()=>{
  if(controller.signal.aborted||!host.isConnected)return false
  const next=read()
  return allowed(next)&&['driverId','revision','periodId','requestId'].every(k=>next[k]===bound[k])
 }
 let busy=false,gate,slider,buttons=[],attempt=0
 const error=document.createElement('div')
 error.id='modeError';error.hidden=true;error.setAttribute('role','alert')
 error.textContent='Не получилось — повторите'
 const setBusy=value=>{
  busy=value
  host.setAttribute('aria-busy',String(value))
  for(const button of buttons){
   button.disabled=value
   if(!value)button.classList.remove('lc-sending')
  }
 }
 function submitOne(action,button){
  if(busy||!owned())return
  const {driverId,periodId,requestId,revision}=bound
  const ticket=++attempt
  setBusy(true)
  button?.classList.add('lc-sending')
  if(!error.hidden){error.hidden=true;resize()}
  submit(Object.freeze({driverId,periodId,requestId,revision,action}),{
   reject(){
    if(!owned()||!busy||ticket!==attempt)return
    setBusy(false);slider?.reset();error.hidden=false;resize()
   }
  })
 }
 if(asked){
  host.innerHTML='<div class="lc-mode-time"><span></span><small></small></div><div class="lc-decisions"><button type="button" disabled data-decision="leave">Оставить</button><button type="button" disabled data-decision="lift">Снять режим</button></div>'
  host.querySelector('span').textContent=bound.since?'В режиме с '+bound.since:'В режиме'
  host.querySelector('small').textContent=bound.asked?'Запрос · '+bound.asked:''
  buttons=[...host.querySelectorAll('button')]
  const fingers=new Set(),earliest=performance.now()+600
  const arm=()=>{clearTimeout(gate);gate=setTimeout(()=>{
   if(!busy&&!fingers.size&&owned())setBusy(false)
  },Math.max(earliest-performance.now(),333))}
  const beforeReady=e=>{
   if(buttons[0].disabled&&!busy){fingers.add(e.pointerId);clearTimeout(gate)}
  }
  const up=e=>{if(fingers.delete(e.pointerId)&&!fingers.size)arm()}
  on(window,'pointerdown',beforeReady,{capture:true})
  on(window,'pointerup',up,{capture:true});on(window,'pointercancel',up,{capture:true})
  on(window,'blur',()=>{if(fingers.size){fingers.clear();arm()}})
  for(const button of buttons)on(button,'click',()=>{
   if(!button.disabled)submitOne(button.dataset.decision,button)
  })
  arm()
 }else{
  const action=inMode?'lift':'enter'
  const title=inMode?'Снять режим тетриса':'Ввести в режим тетриса'
  host.innerHTML='<div id="hiddenMode" class="lc-slide'+(inMode?' lc-out':'')+'"></div>'
  slider=locatorSlide(host.firstChild,title,{reduce,haptic,owned,commit:()=>submitOne(action)})
 }
 host.append(error);error.hidden=!failed
 if(pending){
  busy=true;host.setAttribute('aria-busy','true');slider?.hold()
  host.querySelector('[data-decision="'+pending+'"]')?.classList.add('lc-sending')
 }
 return {destroy(){controller.abort();clearTimeout(gate);slider?.destroy()}}
}

function locatorSlide(el,title,o){
 const {haptic}=o
 const clamp=(n,lo=0,hi=1)=>Math.max(lo,Math.min(hi,n))
 el.classList.add('lc-slide')
 el.innerHTML=`<i class="lc-progress"></i><span>${title}</span><i class="lc-knob"><svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${locatorModePath}</svg></i>`
 el.tabIndex=0;el.setAttribute('role','slider');el.setAttribute('aria-label',title);el.setAttribute('aria-valuemin',0);el.setAttribute('aria-valuemax',100)
 const [fill,label,handle]=el.children
 let p=0,track=null,raf=0,lock=false,zone=0
 let travel=0
 let returning=[]
 function paint(n,tap=false){
  p=clamp(n)
  const z=Math.floor(p*12)
  if(tap&&z!==zone)haptic('tick')
  if(tap&&p>=.85&&el.dataset.done!=='1')haptic('light')
  el.dataset.done=p>=.85?'1':'0';zone=z
  travel=el.clientWidth-el.clientHeight
  const off=p*travel
  handle.style.transform=`translate3d(${off}px,0,0)`
  fill.style.transform=`translate3d(${off-travel}px,0,0)`
  label.style.opacity=clamp(1-p*2.5)
  el.setAttribute('aria-valuenow',Math.round(p*100))
  el.dataset.moved=p>0?'1':'0'
 }
 function settle(end,v=0,invoke=false){
  cancelAnimationFrame(raf)
  returning=[]
  lock=invoke
  const from=p,t=performance.now(),delta=end-from
  const duration=o.reduce?100:end?Math.min(140,72+Math.abs(delta)*440):220
  const slope=o.reduce||!delta?0:clamp(v*duration/delta,0,3)
  if(!end)returning.push({time:t,p})
  function tween(now){
   const k=clamp((now-t)/duration),a=1-k
   // Bounded velocity at release, zero velocity at the stop.
   const fraction=o.reduce?k:1-a*a*a*(1+(3-slope)*k)
   paint(k===1?end:from+delta*fraction)
   if(!end){
    returning.push({time:performance.now(),p})
    if(returning.length>16)returning.shift()
   }
   if(k<1)raf=requestAnimationFrame(tween)
   else if(invoke)o.commit()
  }
  if(Math.abs(delta)<.0001){paint(end);if(invoke)o.commit();return}
  raf=requestAnimationFrame(tween)
 }
 el.onpointerdown=e=>{
  if(lock||track||e.button!==0||!o.owned())return
  const b=handle.getBoundingClientRect()
  const dx=el.getBoundingClientRect().width*(1-el.clientHeight/el.clientWidth)
  if(!(dx>0))return
  if(e.clientX<b.left-10||e.clientX>b.right+10){
   // During a fast return, input can arrive a frame after the finger hit the knob.
   const now=performance.now(),t=Math.abs(now-e.timeStamp)<120?e.timeStamp:now
   const frame=returning.slice().reverse().find(f=>f.time<=t+1&&t-f.time<=70)
   if(!frame||Math.abs(e.clientX-(b.left+b.width/2+(frame.p-p)*dx))>b.width/2+10)return
   paint(frame.p)
  }
  returning=[]
  e.preventDefault();cancelAnimationFrame(raf);el.setPointerCapture(e.pointerId)
  el.classList.add('lc-tracking')
  track={id:e.pointerId,x:e.clientX,p,t:e.timeStamp,l:e.clientX,v:0,dx}
 }
 el.onpointermove=e=>{
  const t=track;if(!t||e.pointerId!==t.id)return
  const dt=e.timeStamp-t.t
  if(dt>1&&e.clientX!==t.l){t.v=(e.clientX-t.l)/t.dx/dt;t.t=e.timeStamp;t.l=e.clientX}
  paint(t.p+(e.clientX-t.x)/t.dx,true)
 }
 function release(e,abort){
  if(!track||track.id!==e.pointerId)return
  const t=track;track=null
  el.classList.remove('lc-tracking')
  const speed=e.timeStamp-t.t<72?t.v:0
  const done=!abort&&p>=.85&&o.owned()
  if(!done&&p>.1)haptic('light')
  settle(+done,speed,done)
 }
 el.onpointerup=e=>{el.onpointermove(e);release(e,false)}
 el.onpointercancel=el.onlostpointercapture=e=>release(e,true)
 el.onkeydown=e=>{
  if(lock||track||!o.owned()||!['ArrowRight','ArrowLeft','Enter','Home','Escape'].includes(e.key))return
  e.preventDefault();e.stopPropagation();cancelAnimationFrame(raf)
  if(e.key==='ArrowRight'||e.key==='ArrowLeft')paint(p+(e.key==='ArrowRight'?.1:-.1),true)
  else if(e.key==='Enter'&&p>=.85){settle(1,0,true)}
  else settle(0)
 }
 const abort=()=>{if(track)release({pointerId:track.id},true);else if(!lock)settle(0)}
 window.addEventListener('blur',abort)
 el.onblur=abort
 paint(0)
 return {reset:()=>settle(0),hold(){lock=true;paint(1)},destroy(){
  window.removeEventListener('blur',abort);el.onblur=null
  lock=true;track=null;cancelAnimationFrame(raf)
  el.onpointerdown=el.onpointermove=el.onpointerup=el.onpointercancel=el.onlostpointercapture=el.onkeydown=null
 }}
}
/* Маршрут дня STAR и текущей смены оператора. Выбор и камера у внешнего контроллера. */
function createLocatorRoute(el, rail, pop, api) {
  const DAY = 86400000, MAX_DAY = 365, today = () => Date.parse(api.today()+'T00:00:00Z')
  const titles = {move:'В пути', stop:'Остановка', visit:'Стоянка', order:'Заказ', base:'База', gap:'Без сигнала'}
  const months = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря']
  const headings = ['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь']
  const weekdays = ['воскресенье','понедельник','вторник','среда','четверг','пятница','суббота']
  const two = n => String(n).padStart(2,'0')
  const number = n => String(n).replace('.',',')
  const clamp = (x,a,b) => Math.min(b,Math.max(a,x))
  const esc = text => String(text ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
  const minutes = value => { const [h,m] = value.split(':').map(Number); return h*60+m }
  const time = n => { n = (Math.round(n)+1440)%1440; return two(Math.floor(n/60))+':'+two(n%60) }
  const clock = (item,t) => time(minutes(item.from) + ((minutes(item.to)-minutes(item.from)+1440)%1440)*t)
  const date = day => new Date(today()-day*DAY)
  const dayName = day => date(day).getUTCDate()+' '+months[date(day).getUTCMonth()]
  const monthOf = day => (date(0).getUTCFullYear()-date(day).getUTCFullYear())*12+date(0).getUTCMonth()-date(day).getUTCMonth()
  const routeOf = s => !(s.op && s.day) && !s.routeLoad && s.route?.items?.length ? s.route : null
  const itemName = (s,item) => (!s.op && item.label) || titles[item.k]
  const itemClass = item => 'lc-rt'+item.k[0].toUpperCase()+item.k.slice(1)
  const hit = (target,selector) => target.closest(selector)
  const focused = () => el.getRootNode().activeElement
  const abort = new AbortController()
  let previous, active, motion, month = 0, suppressClick = false, popEffect, listTop = 0
  el.classList.add('lc-rtBody')
  rail.classList.add('lc-rtRail')
  pop.classList.add('lc-rtPop')
  pop.setAttribute('aria-hidden','true')

  function status(s) {
    const p = s.person || {}, r = routeOf(s)
    if (s.day) return r ? ['Последняя точка в '+r.to,'день закончился'] : null
    const now = api.now()
    if (!p.online) {
      if (p.off === 'self') return ['геолокация выключена','выключил в '+p.off_at]
      if (p.off === 'expired') return ['геопозиции не видно','срок трансляции вышел в '+p.off_at]
      if (p.off === 'last') return ['геопозиции не видно','последняя точка в '+p.off_at]
      if (p.off === 'never') return ['геопозиции не видно','сегодня не включал']
      if (r?.to) return ['Сигнал пропал в '+r.to,(now-minutes(r.to)+1440)%1440+' мин без точек']
      return ['геопозиции не видно','']
    }
    const still = Math.floor(Math.max(p.still || 0,p.device?p.age||0:0)/60)
    if (still >= 5) {
      const duration = still >= 60 ? Math.floor(still/60)+' ч'+(still%60?' '+still%60+' мин':'') : still+' мин'
      return ['Стоит здесь с '+(p.stood || time(now-still)),'уже '+duration]
    }
    return ['Сейчас в пути','точка '+(r?.to || time(now-Math.floor((p.age || 0)/60)))]
  }
  function itemText(s) {
    const r = routeOf(s), item = r?.items[s.segment]
    if (!item) {
      const [title,detail] = status(s) || ['','']
      return {title,detail,period:r ? r.from+'–'+r.to : ''}
    }
    const title = itemName(s,item)
    let detail = item.min+' мин'
    if (item.k === 'move' && item.km!=null) detail = number(item.km)+' км за '+detail
    if (item.k === 'gap') detail += s.op ? ' · точек не было' : ' · ехал, точек не было'
    if (!s.op && item.address) detail += ' · '+item.address
    const ongoing = !s.day && item.ongoing
    return {title,detail,period:item.from+'–'+(ongoing?'сейчас':item.to)}
  }
  function readout(s) {
    const {title,detail,period} = itemText(s)
    const stamp = period ? '<time>'+esc(period).replace('сейчас','<span>сейчас</span>')+'</time>' : ''
    return '<div class="lc-rtReadout"><div><strong>'+esc(title)+'</strong>'+stamp+'</div><small>'+esc(detail)+'</small></div>'
  }
  function stats(r) {
    const last = r.stops%10, teens = r.stops%100
    const stops = teens>=11 && teens<=14 ? 'остановок' : last===1 ? 'остановка' : last>=2 && last<=4 ? 'остановки' : 'остановок'
    const metric = (n,unit) => '<div><b>'+n+'</b><span>'+unit+'</span></div>'
    return '<div class="lc-rtStats">'+metric(number(r.km),'км')+metric(Math.floor(r.moving/60)+':'+two(r.moving%60),'в пути')+metric(r.stops,stops)+'</div>'
  }
  function strip(s) {
    const r = routeOf(s)
    if (!r) return '<div class="lc-rtEmpty">'+(s.routeLoad==='pending'?'считаю…':s.routeLoad==='failed'?'Не удалось загрузить маршрут':'нет маршрута')+'</div>'
    const spans = r.items.map((item,i) => '<i class="'+itemClass(item)+(s.segment===i?' lc-rtOn':'')+'" style="flex-grow:'+Math.max(.001,item.min)+'"></i>').join('')
    return '<div class="lc-rtBar'+(r.items.length>=40?' lc-rtDense':'')+'" tabindex="0" role="slider" aria-label="Маршрут '+(s.op?'смены':'дня')+'" aria-valuemin="0" aria-valuemax="'+r.items.length+'" aria-valuenow="'+(s.segment+1)+'">'+
      '<div class="lc-rtStrip'+(s.segment>=0?' lc-rtPicked':'')+'">'+spans+'</div><span class="lc-rtCursor" hidden></span>'+
      '<div class="lc-rtTimes"><span>'+r.from+'</span><span>'+r.to+'</span></div></div>'
  }
  function intervals(s,items) {
    const open = !!s.intervals
    const toggle = '<button type="button" class="lc-solid lc-rtToggle" data-rt="intervals" aria-expanded="'+open+'">'+
      api.icon('history',18)+'Интервалы<span aria-hidden="true">'+items.length+'</span>'+api.icon('right',15)+'</button>'
    if (!open) return toggle
    // Сохраняем порядок смены при переходе через полночь. Границы и длительность
    // приходят отдельно и могут быть округлены с разной точностью.
    const rows = items.map((item,i) =>
      '<li><button type="button" data-rt="interval" data-index="'+i+'" aria-pressed="'+(s.segment===i)+'">'+
        '<span class="lc-rtPeriod">'+esc(item.from)+'–'+esc(item.to)+'</span>'+
        '<i class="'+itemClass(item)+'" aria-hidden="true"></i>'+
        '<strong>'+esc(itemName(s,item))+'</strong><span class="lc-rtDuration">'+esc(item.min)+' мин</span>'+
      '</button></li>').join('')
    const room = s.h-s.ceil-s.floor
    const count = s.tablet ? (s.wide ? 4 : 5) : Math.min(4, (room<666 ? 2 : room<756 ? 3 : 4)+Number(!!s.op))
    return toggle+'<ol class="lc-rtIntervals" role="list" aria-label="Интервалы '+(s.op?'текущей смены':'за день')+'" style="--rt-rows:'+count+'">'+rows+'</ol>'
  }
  function cmd(name,icon,label,disabled=false) {
    return '<button class="lc-solid'+(icon==='close'?' lc-rtClose':'')+'" type="button" data-rt="'+name+'" aria-label="'+label+'"'+(disabled?' disabled':'')+'>'+api.icon(icon,icon==='close'?16:18)+'</button>'
  }
  function dayPage(s) {
    const r = routeOf(s)
    if (s.collapsed && !s.tablet) return '<div class="lc-rtFold">'+strip(s)+'</div>'
    const title = s.day === 0 ? 'Сегодня' : s.day === 1 ? 'Вчера' : dayName(s.day)
    const reset = s.day ? '<button type="button" class="lc-solid lc-rtToday" data-rt="today" aria-label="Сегодня"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4.6 8.6a8.3 8.3 0 1 1-.2 6.4M4.5 3.6v5.3h5.3M12 7.8v4.4l2.8 1.7"/></svg></button>' : ''
    let html = s.op ? '' : '<div class="lc-rtDayHead">'+cmd('older','left','Предыдущий день',s.day>=MAX_DAY)+
      '<div class="lc-rtDateTools"><button class="lc-solid lc-rtDate'+(s.day?' lc-rtPast':'')+'" type="button" data-rt="calendar" aria-label="Календарь, '+dayName(s.day)+'">'+title+api.icon('calendar',17)+'</button>'+reset+'</div>'+
      cmd('newer','right','Следующий день',!s.day)+'</div>'
    if (r) {
      html += (s.intervals&&!s.tablet?'':stats(r))+'<div class="lc-rtCard" data-rt-swipe="card"><div class="lc-rtTrack">'+readout(s)+'</div></div>'
      if (!s.wide) html += strip(s)
      html += intervals(s,r.items)
    } else if (s.routeLoad) {
      const failed=s.routeLoad==='failed'
      html+='<div class="lc-rtLoad'+(s.wide?' lc-rtWide':'')+'" role="status">'+(failed?'Не удалось загрузить маршрут<button class="lc-solid lc-rtRetry" data-rt="retry" type="button">Повторить</button>':'Считаю маршрут…')+'</div>'
      if (!failed && !s.wide) html+='<div class="lc-rtEmpty">считаю…</div>'
    } else {
      html += '<div class="lc-rtEmpty">'+(s.op?'Маршрута за смену ещё нет':s.day?'Маршрута за этот день нет':'Маршрута за сегодня ещё нет')+'</div>'
      if (!s.day && s.person) html += '<div class="lc-rtStatic">'+readout(s)+'</div>'
      if (!s.wide) html+=strip(s)
    }
    return '<div class="lc-rtDay">'+html+'</div>'
  }
  function monthPage(s,m) {
    const year = date(0).getUTCFullYear(), at = date(0).getUTCMonth()-m, start = new Date(Date.UTC(year,at,1))
    const offset = (start.getUTCDay()+6)%7, count = new Date(Date.UTC(year,at+1,0)).getUTCDate()
    const heading = headings[start.getUTCMonth()]+' '+start.getUTCFullYear()
    const selected = m===monthOf(s.day) ? '<small>'+dayName(s.day)+', '+weekdays[date(s.day).getUTCDay()]+'</small>' : ''
    let cells = ''
    for (let d=1;d<=count;d++) {
      const diff = (today()-start.getTime())/DAY-d+1
      const classes = 'lc-solid'+(diff>30?' lc-rtMuted':'')+(diff===0?' lc-rtNow':'')
      cells += '<button type="button" data-rt="date" data-day="'+diff+'" class="'+classes+'" aria-pressed="'+(s.day===diff)+'" aria-label="'+dayName(diff)+' '+start.getUTCFullYear()+'"'+
        (d===1?' style="grid-column:'+(offset+1)+'"':'')+(diff<0 || diff>MAX_DAY?' disabled':'')+'><span>'+d+'</span></button>'
    }
    return '<div class="lc-rtMonth"><div class="lc-rtCalHead"><strong>'+heading+selected+'</strong>'+
      cmd('lastMonth','left','Предыдущий месяц',m===monthOf(MAX_DAY))+cmd('nextMonth','right','Следующий месяц',!m)+cmd('close','close','Закрыть календарь')+'</div>'+
      '<div class="lc-rtWeek" aria-hidden="true"><span>Пн</span><span>Вт</span><span>Ср</span><span>Чт</span><span>Пт</span><span>Сб</span><span>Вс</span></div><div class="lc-rtDays">'+cells+'</div></div>'
  }
  function render(s) {
    const calendar = !s.op && s.calendar
    const swipe = s.op ? '' : ' data-rt-swipe="'+(calendar?'month':'day')+'"'
    el.innerHTML = '<div class="lc-rtViewport"'+swipe+'><div class="lc-rtTrack">'+(calendar ? monthPage(s,month) : dayPage(s))+'</div></div>'
    rail.innerHTML = s.wide && !calendar ? strip(s) : ''
  }

  function trackFor(kind) {
    return el.querySelector('[data-rt-swipe="'+kind+'"] > .lc-rtTrack')
  }
  // Сдвигаем только список отрезков, не шторку и не список людей под ней.
  function reveal(list,row) {
    const top = row.offsetTop, end = top + row.offsetHeight
    if (top < list.scrollTop) list.scrollTop = top
    else if (end > list.scrollTop+list.clientHeight) list.scrollTop = end-list.clientHeight
  }
  function shade(s,instant=false) {
    const bar = (s.wide ? rail : el).querySelector('.lc-rtBar')
    if (!bar || !routeOf(s)) return
    const line = bar.querySelector('.lc-rtStrip')
    line.classList.toggle('lc-rtPicked',s.segment>=0)
    line.classList.toggle('lc-rtInstant',instant)
    ;[...line.children].forEach((node,i) => node.classList.toggle('lc-rtOn',i===s.segment))
    const {title,period} = itemText(s)
    bar.setAttribute('aria-valuenow',s.segment+1)
    bar.setAttribute('aria-valuetext',s.segment<0?(s.op?'Вся смена':'Весь день'):title+' '+period)
    const list = el.querySelector('.lc-rtIntervals')
    if (list) {
      list.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false')
      const row = list.children[s.segment]
      if (row) {
        row.firstElementChild.setAttribute('aria-pressed','true')
        reveal(list,row)
      }
    }
  }
  function position(s) {
    const area = s.wide ? rail : el, stripe = area.querySelector('.lc-rtStrip')
    const item = routeOf(s)?.items[s.segment]
    if (s.fraction==null || !item || !stripe || s.calendar || s.view!=='route') {
      const cursor = area.querySelector('.lc-rtCursor')
      if (cursor) cursor.hidden = true
      pop.hidden = true
      return
    }
    const slice = stripe.children[s.segment]
    if (!slice) {pop.hidden=true;return}
        const rect = slice.getBoundingClientRect(), zone = stripe.getBoundingClientRect()
    const frame = pop.parentElement.getBoundingClientRect()
    const cx = rect.left + rect.width * clamp(s.fraction,0,1)
    const cursor = stripe.nextElementSibling
    cursor.hidden = false
    cursor.style.transform = 'translate3d('+(cx-zone.left)+'px,0,0)'
    let x = clamp(cx-frame.left-32,12,s.w-76), y = s.top-50
    if (s.wide) y = rail.getBoundingClientRect().top-frame.top-50
    else if (s.tablet) {
      x = 16+380+14
      y = zone.top+zone.height/2-frame.top-18
    }
    pop.style.left = x+'px'
    pop.style.top = y+'px'
    const stamp = clock(item,s.fraction)
    if (pop.textContent!==stamp) pop.textContent = stamp
    if (pop.hidden) {
      pop.hidden = false
      popEffect?.cancel()
      popEffect = pop.animate(s.reduced ? [{opacity:0},{opacity:1}] :
        [{opacity:0,transform:'scale(.72)'},{opacity:1,transform:'scale(1)'}],
        {duration:(s.reduced?200:250),easing:'cubic-bezier(.18,.85,.25,1)'})
    }
  }

  /* Каждая линия стоит в центре ленты из трёх страниц. Страницы по краям
     появляются только во время жеста. Пружину можно перехватить на любом кадре. */
  function neighbour(s,kind,side) {
    if (kind==='month') return month-side
    if (kind==='day') return s.day-side
    const n = s.route.items.length
    return ((s.segment+1+side+n+1)%(n+1))-1
  }
  function possible(kind,target) {
    return kind==='card' || (target>=0 && target<=(kind==='day'?MAX_DAY:monthOf(MAX_DAY)))
  }
  function putGuest(track,page,side) {
    page.setAttribute('aria-hidden','true')
    page.setAttribute('inert','')
    page.classList.add('lc-rtGuest')
    page.dataset.side = side
    page.style.left = 'calc('+side*100+'% + '+side*12+'px)'
    track.appendChild(page)
  }
  function addGuest(track,s,kind,side) {
    if (track.querySelector(':scope > [data-side="'+side+'"]')) return true
    const next = neighbour(s,kind,side)
    if (!possible(kind,next)) return false
    let html
    if (kind==='month') html = monthPage(s,next)
    else if (kind==='card') html = readout({...s,segment:next})
    else {
      html = dayPage({...s,...api.routeForDay(next),day:next,segment:-1,fraction:null})
    }
    const holder = document.createElement('template')
    holder.innerHTML = html
    putGuest(track,holder.content.firstElementChild,side)
    return true
  }
  function offset(track,x) {track.style.transform = 'translate3d('+x+'px,0,0)'}
  function stopMotion(keep=false) {
    if (!motion) return
    const {frame,track} = motion
    cancelAnimationFrame(frame)
    if (!keep) {
      track.style.transform=''
      track.querySelectorAll(':scope > .lc-rtGuest').forEach(node=>node.remove())
    }
    motion = null
  }
  function settle(track,kind,from,velocity=0) {
    stopMotion()
    const thrown = Math.abs(velocity)>450, w = 2*Math.PI/(thrown ? .32 : .35)
    const k = 2*w*(thrown ? .86 : 1)
    const animation = motion = {track,kind,x:from,v:clamp(velocity,-3600,3600)}
    let last = performance.now()
    const step = now => {
      if (motion!==animation) return
      const dt = Math.min(.032,Math.max(0,now-last)/1000)
      last = now
      const count = Math.max(1,Math.ceil(dt/.004)), h=dt/count
      for (let i=0;i<count;i++) {
        animation.v -= (w*w*animation.x + k*animation.v)*h
        animation.x += animation.v*h
      }
      if (Math.abs(animation.x)<.4 && Math.abs(animation.v)<20) {stopMotion();return}
      offset(track,animation.x)
      animation.frame=requestAnimationFrame(step)
    }
    offset(track,from)
    animation.frame=requestAnimationFrame(step)
  }
  function depart(kind) {
    const track = trackFor(kind)
    if (!track) return null
    const inertia = motion?.track===track ? motion : active?.track===track ? active : null
    const result = {page:track.firstElementChild,x:inertia?.x || 0,v:inertia?.v || 0}
    stopMotion()
    return result
  }
  function arrive(kind,old,side) {
    const track = trackFor(kind)
    if (!track) return
    if (!old || !side || api.state().reduced) {
      track.animate([{opacity:.06},{opacity:1}],{duration:200,easing:'ease-out'})
      return
    }
    const width=track.clientWidth+12
    putGuest(track,old.page,-side)
    settle(track,kind,old.x+side*width,old.v)
  }
  function take(mark) {
    const find = q => [...el.querySelectorAll(q),...rail.querySelectorAll(q)].find(n => !n.disabled && !n.closest('[inert]'))
    ;((mark && find(mark)) || find('[data-rt="close"],[data-rt="calendar"],[data-rt="intervals"]'))?.focus({preventScroll:true})
  }
  function setMonth(next) {
    if (!possible('month',next) || month===next) return
    const old = depart('month'), side = Math.sign(month-next)
    const held = el.contains(focused()) && focused().dataset.rt
    month = next
    render(api.state())
    if (held) take('[data-rt="'+held+'"]')
    arrive('month',old,side)
  }
  function update(mode) {
    const s = api.state(), last=previous
    previous = {...s}
    if (mode==='scrub' || mode==='segment') {
      const track = trackFor('card')
      if (last?.segment===-1) (s.wide ? rail : el).querySelector('.lc-rtStrip')?.getAnimations().forEach(a=>a.cancel())
      if (last?.segment!==s.segment) {
        if (track && routeOf(s)) {
          const old=depart('card')
          track.innerHTML=readout(s)
          if (mode==='segment') {
            const side = active?.kind==='card' ? active.side : Math.abs(last?.segment-s.segment)===1 ? Math.sign(s.segment-last.segment) : 0
            arrive('card',old,side)
          }
        }
        shade(s,mode==='scrub')
      }
      if (mode==='segment') (s.wide ? rail : el).querySelector('.lc-rtStrip')?.classList.remove('lc-rtInstant')
      position(s)
      return
    }
    if (mode==='resize' && last && ['collapsed','wide','tablet','day','id','calendar','view','route','routeLoad','reduced','intervals','op','h','ceil','floor'].every(k=>last[k]===s[k])) {
      position(s)
      return
    }
    const paging = mode==='day' && !s.op && last && !last.calendar && !s.calendar
    const refocus = mode==='intervals' && focused()?.dataset.rt==='intervals'
    if (mode==='view' || mode==='reset' || last?.day!==s.day || last?.id!==s.id || last?.op!==s.op) listTop=0
    else listTop=el.querySelector('.lc-rtIntervals')?.scrollTop ?? listTop
    const held = focused(), inside = el.contains(held) || rail.contains(held), mark = !inside ? '' : held.dataset.index!=null ? '[data-index="'+held.dataset.index+'"]' :
      held.dataset.rt ? '[data-rt="'+held.dataset.rt+'"]' : held.classList.contains('lc-rtBar') ? '.lc-rtBar' : ''
    const old = paging ? depart('day') : null
    stopMotion()
    if (!paging) active=null
    if (s.calendar && (!last?.calendar || mode==='reset')) month=monthOf(s.day)
    render(s)
    const list = el.querySelector('.lc-rtIntervals')
    if (list) list.scrollTop=listTop
    if (refocus) el.querySelector('.lc-rtToggle')?.focus({preventScroll:true})
    else if (inside) take(s.calendar && !last?.calendar ? '[data-rt="date"][aria-pressed="true"]' : mark)
    shade(s)
    if (paging) arrive('day',old,Math.sign(last.day-s.day))
    if (mode==='calendar' || (mode==='day' && last?.calendar)) {
      const first=el.firstElementChild
      first.animate(s.reduced ? [{opacity:0},{opacity:1}] :
        [{opacity:0,transform:'translateY(5px) scale(.98)'},{opacity:1,transform:'none'}],
        {duration:(s.reduced?200:300),easing:'cubic-bezier(.2,.8,.2,1)'})
    }
    if (s.view==='route' && (mode==='view'||mode==='reset') && s.segment<0 && !s.calendar) {
      const line=(s.wide ? rail : el).querySelector('.lc-rtStrip')
      line?.animate(s.reduced ? [{opacity:0},{opacity:1}] :
        [{clipPath:'inset(0 100% 0 0 round 7px)'},{clipPath:'inset(0 0 0 0 round 7px)'}],
        {duration:(s.reduced?200:900),easing:'linear'})
    }
    position(s)
  }

  /* Берём реальные границы после flex-layout. Между цветными кусками 2 точки,
     середина каждого зазора определяет, к какому отрезку относится касание. */
  function scrub(e) {
    const drag = active
    const px = e.clientX
    let idx = drag.ranges.findIndex(rect=>px<=rect.right+1)
    if (idx<0) idx=drag.ranges.length-1
    const r=drag.ranges[idx], t=clamp((px-r.left)/r.width,0,1)
    if (drag.index!==undefined && drag.index!==idx) api.haptic()
    drag.index=idx
    if (Math.abs(px-drag.start)>4 || idx!==drag.original) drag.moved=true
    api.scrub(idx,t)
  }
  function down(e) {
    if (e.button!==0 || !e.isPrimary || active) return
    suppressClick=false
    if (hit(e.target,'.lc-rtIntervals,.lc-rtToggle')) {
      // Нативный скролл списка не должен начинать жест листания дней.
      e.stopPropagation()
      return
    }
    const bar = hit(e.target,'.lc-rtBar'), viewport=hit(e.target,'[data-rt-swipe]')
    if (!bar && !viewport) return
    e.stopPropagation()
    const s=api.state()
    if (bar) {
      e.preventDefault()
      bar.setPointerCapture(e.pointerId)
      const ranges=[...bar.querySelector('.lc-rtStrip').children].map(node=>node.getBoundingClientRect())
      active={kind:'time',id:e.pointerId,start:e.clientX,original:s.segment,ranges}
      scrub(e)
      return
    }
    const kind=viewport.dataset.rtSwipe, track=viewport.firstElementChild
    const button = hit(e.target,'button')
    if (button?.disabled) return
    const caught=motion?.track===track?motion:null
    if (motion) stopMotion(!!caught)
    const startX=caught?.x||0
    active={kind,track,id:e.pointerId,start:e.clientX,startX,x:startX,at:performance.now(),
      last:e.clientX,width:track.clientWidth+12,v:0,side:0}
    ;(button || viewport).setPointerCapture(e.pointerId)
  }
  function move(e) {
    if (e.pointerId!==active?.id) return
    e.stopPropagation()
    if (active.kind==='time') {scrub(e);return}
    const a=active, s=api.state(), dx=e.clientX-a.start
    if (!a.moved && Math.abs(dx)<5) return
    a.moved=suppressClick=true
    const now=performance.now(),dt=Math.max(2,now-a.at)
    const v=(e.clientX-a.last)*1000/dt
    a.v=dt>80?v:a.v*.38+v*.62
    a.last=e.clientX
    a.at=now
    const raw=dx+a.startX
    a.side=raw>0 ? -1 : 1
    const allowed=possible(a.kind,neighbour(s,a.kind,a.side))
    if (s.reduced) {a.x=dx;return}
    if (allowed) addGuest(a.track,s,a.kind,a.side)
    const max=allowed ? a.width : 0
    const over=Math.max(0,Math.abs(raw)-max)
    a.x=over ? Math.sign(raw)*(max+over*a.width*.55/(a.width+over*.55)) : raw
    offset(a.track,a.x)
  }
  function up(e) {
    if (e.pointerId!==active?.id) return
    e.stopPropagation()
    const a=active, s=api.state(), cancel=e.type!=='pointerup'
    if (a.kind==='time') {
      if (!cancel) scrub(e)
      active=null
      api.pick(cancel ? a.original : a.moved ? a.index : -1)
      return
    }
    if (performance.now()-a.at>85 || cancel) a.v=0
    const dest=neighbour(s,a.kind,a.side)
    const project=a.x+a.v*.18
    const commit=!cancel && a.moved && possible(a.kind,dest) && -a.side*project>a.width*.27
    if (commit) {
      if (a.kind==='card') api.pick(dest)
      else if (a.kind==='day') api.day(dest)
      else setMonth(dest)
    } else if (a.x && !s.reduced) settle(a.track,a.kind,a.x,a.v)
    active=null
  }
  function click(e) {
    const button=hit(e.target,'button[data-rt]')
    if (!button || button.disabled) return
    e.stopPropagation()
    if (suppressClick && e.detail) {suppressClick=false;return}
    const s=api.state()
    switch (button.dataset.rt) {
      case 'intervals':api.intervals(!s.intervals);break
      case 'interval':{
        const i = Number(button.dataset.index)
        if (routeOf(s)?.items[i]) api.pick(s.segment===i ? -1 : i)
        break
      }
      case 'calendar':api.calendar(true);break
      case 'close':api.calendar(false);break
      case 'older':api.day(s.day+1);break
      case 'newer':api.day(s.day-1);break
      case 'today':api.day(0);break
      case 'retry':api.retryRoute();break
      case 'lastMonth':setMonth(month+1);break
      case 'nextMonth':setMonth(month-1);break
      case 'date':Number(button.dataset.day)===s.day ? api.calendar(false) : api.day(Number(button.dataset.day));break
    }
  }
  function keyboard(e) {
    const list=hit(e.target,'.lc-rtIntervals')
    if (list) {
      const i=Number(e.target.dataset.index), last=list.children.length-1
      const targets={Home:0,End:last,ArrowDown:Math.min(last,i+1),ArrowUp:Math.max(0,i-1)}
      if (!Object.hasOwn(targets,e.key)) return
      e.preventDefault()
      e.stopPropagation()
      const row=list.children[targets[e.key]]
      row.firstElementChild.focus({preventScroll:true})
      reveal(list,row)
      return
    }
    if (!hit(e.target,'.lc-rtBar')) return
    const s=api.state(), last=s.route.items.length-1
    const targets={Home:0,End:last,ArrowRight:Math.min(last,s.segment+1),ArrowLeft:Math.max(-1,s.segment-1),Enter:-1,' ':-1}
    if (!Object.hasOwn(targets,e.key)) return
    e.preventDefault()
    e.stopPropagation()
    api.pick(targets[e.key])
  }
  for (const root of [el,rail]) {
    const events={pointerdown:down,pointermove:move,pointerup:up,pointercancel:up,lostpointercapture:up,click,keydown:keyboard}
    for (const [type,fn] of Object.entries(events)) root.addEventListener(type,fn,{signal:abort.signal})
  }
  return {
    update,
    reposition(){position(api.state())},
    busy:()=>!!(active||motion),
    destroy(){abort.abort();stopMotion();popEffect?.cancel();pop.hidden=true;active=null}
  }
}
/* Карта. Единица — точка плиток пятнадцатого приближения, k — единиц на точку экрана. Координаты людей
   не меняются, все жесты считаются в CSS px экрана. */
const WORLD=TILE*2**DEEP, HOME={x:project15(25.15,55.25).x,y:project15(25.15,55.25).y,k:16};
let lastView=null;                       // где карта стояла в прошлый раз: первый кадр не с начала города
function createLocatorMap(el,api){
  'use strict';
  const ns='lc-', create=(tag,cls,parent=el)=>{
    const node=document.createElement(tag);
    node.className=ns+cls; parent.appendChild(node);
    return node;
  };
  const base=create('div','map-canvas'), ink=create('canvas','map-canvas'),
        pins=create('div','map-pins'), c=ink.getContext('2d'),
        ruler=document.createElement('canvas').getContext('2d');
  base.setAttribute('aria-hidden','true'); ink.setAttribute('aria-hidden','true');
  el.classList.add('lc-map'); el.tabIndex=0;
  el.setAttribute('role','group'); el.setAttribute('aria-label','Карта Дубая');
  const controller=new AbortController(), listen=(target,type,fn,opts={})=>
    target.addEventListener(type,fn,{...opts,signal:controller.signal});
  const clamp=(n,lo,hi)=>Math.max(lo,Math.min(n,hi)), unit=n=>clamp(n,0,1),
        mix=(a,b,t)=>a+(b-a)*t, dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y),
        now=()=>performance.now(), motion=(t,seconds=.35)=>{
          if(t>=1) return 1;
          const u=Math.max(0,t)*Math.PI*2*.45/seconds;
          return 1-(1+u)*Math.exp(-u);
        };
  let s,cam,flight=null,coast=null,manual=false,focus='auto',fan=null,
      dirty=true,frame=0,destroyed=false,mapType,sheet=null,past=null,track=null,reveal=null,inked=false,
      tail=0,liveTween=null,positions=new Map(),initial=false,fade=null,returnPin=null;
  const nodes=new Map(), widths=new Map(), fingers=new Map();
  const person=p=>positions.has(p.id)?{...p,...positions.get(p.id)}:p;
  const people=()=>s.people.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)).map(person);
  const selected=()=>people().find(p=>p.id===s.id), routing=()=>s.view==='route'||s.shift;
  const point=({x,y})=>({x:(x-cam.x)/cam.k+s.w/2,y:(y-cam.y)/cam.k+s.h/2});
  const world=(p,at=cam,view=s)=>({x:at.x+(p.x-view.w/2)*at.k,y:at.y+(p.y-view.h/2)*at.k});
  function bounds(view=s){
    const {w,h,tablet,wide,floor}=view,left=tablet?412:0,right=tablet?w-16:w,top=view.ceil;
    const bottom=tablet?h-floor-(view.view==='route'?(wide?80:0):72):
      (view.top>top+140&&view.top<=h?view.top:Math.round(h*.52));
    return {left,right,top,bottom,w:right-left,h:bottom-top,x:(left+right)/2,y:(top+bottom)/2};
  }
  function constrain(at){
    const k=clamp(at.k,1/16,4096), edge=n=>clamp(n,0,WORLD);
    return {x:edge(at.x),y:edge(at.y),k};
  }
  function aim(p,k,at=bounds()){
    return constrain({x:p.x+(s.w/2-at.x)*k,y:p.y+(s.h/2-at.y)*k,k});
  }
  function limits(points){
    const xs=points.map(p=>p.x),ys=points.map(p=>p.y),
      left=Math.min(...xs),right=Math.max(...xs),top=Math.min(...ys),bottom=Math.max(...ys);
    return {x:(left+right)/2,y:(top+bottom)/2,w:right-left,h:bottom-top};
  }
  /* Верхняя капсула занимает только правый угол. Сдвигаем кадр по вертикали,
     когда крайняя метка попала бы под неё. Маршрут учитываем по всем вершинам. */
  function framePoints(items,kind='all'){
    const box=bounds(), extent=limits(items), list=kind==='all',
      inset=s.tablet?(s.wide?57:44):list?Math.min(38,box.w*.088):40,
      ypad=s.tablet?60:list?43:48;
    const notice=s.loading==='missed'&&list;
    const yspace=notice&&!s.tablet?70+(s.w<380?26:48):2*ypad+(list?8:0);
    const minK=s.tablet?(s.wide?3:4.6):1.8;
    const k=Math.max(kind==='piece'?1.45:list?minK:2,
      extent.w/Math.max(100,box.w-2*inset),extent.h/Math.max(110,box.h-yspace));
    let y=box.y-(list?9:0), minY=-Infinity;
    for(const p of items){
      const x=box.x+(p.x-extent.x)/k;
      if(notice&&Math.abs(x-box.x)<(s.tablet?136:110))minY=Math.max(minY,box.top+(s.tablet?82:70)-(p.y-extent.y)/k);
      if(x>s.w-(s.tablet?102:90)) minY=Math.max(minY,box.top+97+(s.tablet?38:list?26:21)-(p.y-extent.y)/k);
      if(!s.tablet&&x<90) minY=Math.max(minY,box.top+48+(list?26:21)-(p.y-extent.y)/k);
    }
    y=Math.min(Math.max(minY,y),box.bottom-29-extent.h/(2*k));
    return aim(extent,k,{x:box.x,y});
  }
  /* На планшете оставляем в кадре соседние точки. Проверяем девять положений
     вокруг центра свободной области, не сдвигая метки относительно карты. */
  function tabletPerson(p){
    const b=bounds(),near=[];
    for(const v of people())if(dist(v,p)>90&&near.every(q=>dist(v,q)>90))near.push(v);
    const baseK=s.wide?2.6:4;
    if(!near.length)return aim(p,baseK);
    const nearest=Math.min(...near.map(v=>Math.max(
      Math.abs(v.x-p.x)/(b.w*.63-45),Math.abs(v.y-p.y)/(b.h*.60-45))));
    const k=clamp(nearest,baseK,Math.min(s.wide?2.9:6.25,framePoints([p,...near]).k*.9));
    let best=-Infinity,at=b;
    for(const dx of [0,-.13,.13])for(const dy of [0,-.10,.10]){
      const x=b.x+b.w*dx,y=b.y+b.h*dy;
      let score=-Math.abs(dx)-Math.abs(dy);
      for(const v of near){
        const u=x+(v.x-p.x)/k,t=y+(v.y-p.y)/k;
        const room=Math.min(u-b.left,b.right-u,t-b.top,b.bottom-t,
          Math.max(s.w-70-u,t-b.top-103));
        if(room>=35)score+=1+Math.min(room/260,.6);
        else if(room>-28)score-=.24;
      }
      if(score>best){best=score;at={x,y}}
    }
    return aim(p,k,at);
  }
  function target(){
    const p=selected();
    if(focus==='close'&&p)return aim(p,.64);
    if(routing()&&s.view!=='list'&&track?.all.length){
      const piece=focus==='piece'&&track.parts[s.segment];
      if(piece) return piece.dot?aim(piece.dot,1.5):framePoints(piece.path,'piece');
      return framePoints(track.all,'route');
    }
    // У дня без трека нет исторической точки. Не подменяем её текущей.
    if((s.view==='card'||routing()&&!s.day)&&p) return s.tablet?tabletPerson(p):aim(p,1.55);
    const all=people();
    return all.length?framePoints(all):cam||lastView||HOME;
  }
  function place(next){
    const a=constrain(next);
    if(!cam||a.x!==cam.x||a.y!==cam.y||a.k!==cam.k){cam=a; dirty=true}
  }
  function animateTo(next,immediate=false,ms=450){
    coast=null; flight=null;
    if(immediate||!cam||s.reduced||Math.abs(cam.k-next.k)+dist(cam,next)<.001){
      place(next);
      if(cam&&s.reduced&&!immediate)base.animate?.([{opacity:0},{opacity:1}],{duration:200});
      return;
    }
    flight={from:cam,to:next,start:now(),duration:ms};
    sheet?.prepare(next,s.w,s.h);
  }
  function advance(t){
    if(flight){
      const {from:a,to:b,start,duration}=flight, u=unit((t-start)/duration), p=motion(u);
      const k=a.k*Math.pow(b.k/a.k,p);
      const q=a.k>b.k?1-(1-p)*k/a.k:p*k/b.k;
      place({x:mix(a.x,b.x,q),y:mix(a.y,b.y,q),k});
      if(u===1){place(b);flight=null}
    }else if(coast){
      const dt=clamp(t-coast.last,0,36)/1000, decay=Math.exp(-dt*6.6);
      const run=cam.k*(1-decay)/6.6;
      place({x:cam.x-coast.vx*run,y:cam.y-coast.vy*run,k:cam.k});
      coast.vx*=decay; coast.vy*=decay; coast.last=t;
      if(Math.hypot(coast.vx,coast.vy)<8)coast=null;
    }
  }
  function snapshot(time){
    if(!ink.width||!cam||!ink.animate)return;
    fade?.remove();
    const copy=ink.cloneNode();
    copy.setAttribute('aria-hidden','true');
    copy.getContext('2d').drawImage(ink,0,0);
    ink.after(copy);fade=copy;
    const a=copy.animate([{opacity:1},{opacity:0}],{duration:time,easing:'ease-out'});
    a.onfinish=()=>{copy.remove();if(fade===copy)fade=null};
  }
  /* Подложка. Слой сменили — новый проявляется над прежним, когда его плитки пришли. */
  function chart(kind){
    past?.destroy();past=sheet;
    sheet=createTiles(base,kind,()=>{dirty=true;request()},api.washOff);
    if(past)sheet.reveal(s.reduced?200:350,()=>{past?.destroy();past=null});
  }
  function paintMap(){
    const rest=!flight&&!coast&&!fingers.size;
    past?.place(cam,s.w,s.h,'fly');
    if(!sheet.place(cam,s.w,s.h,flight?'fly':rest?'rest':'drag')){
      clearTimeout(tail);tail=setTimeout(()=>{dirty=true;request()},140);
    }
    api.updateWash(sheet);
    dirty=false;
  }

  /* Линия и полоса используют одни индексы. Внутри пути точку ведёт
     пройденная длина ломаной, поэтому частота вершин не меняет скорость. */
  function readTrack(route){
    if(!route?.items?.length)return null;
    const all=[], parts=[];
    let sum=0;
    route.items.forEach((v,i)=>{
      const dot=Number.isFinite(v.x)&&Number.isFinite(v.y)?{x:v.x,y:v.y}:null;
      const path=dot?[dot]:(v.p||[]).map(([x,y])=>({x,y}));
      const lengths=[0];
      for(let j=1;j<path.length;j++)lengths[j]=lengths[j-1]+dist(path[j-1],path[j]);
      const len=lengths[lengths.length-1];
      parts.push({v,i,dot,path,lengths,len,start:sum,line:null}); sum+=len;
      all.push(...path);
    });
    return {all,parts,total:sum,end:all[all.length-1],o:all[0]};
  }
  function outline(path){
    const line=new Path2D(),{x,y}=track.o;
    path.forEach((p,j)=>j?line.lineTo(p.x-x,p.y-y):line.moveTo(p.x-x,p.y-y));
    return line;
  }
  function partial(part,f){
    const {path,lengths,len}=part, to=len*unit(f);
    if(f>=1||!len)return path;
    let j=1;
    while(j<path.length&&lengths[j]<to)j++;
    if(j>=path.length)return path;
    const a=path[j-1],b=path[j],u=(to-lengths[j-1])/(lengths[j]-lengths[j-1]||1);
    return [...path.slice(0,j),{x:mix(a.x,b.x,u),y:mix(a.y,b.y,u)}];
  }
  function glow(p,r=8,color='#fff'){
    const {x,y}=point(p);
    c.save();c.fillStyle=color;c.shadowColor='rgba(12,9,20,.48)';c.shadowBlur=10;
    c.beginPath();c.arc(x,y,r+5,0,Math.PI*2);c.globalAlpha=.27;c.fill();
    c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.globalAlpha=1;c.fill();c.restore();
  }
  function paintTrack(t,markers){
    if(!track?.all.length)return;
    const selectedPart=s.shift?null:track.parts[s.segment];
    const elapsed=reveal?unit((t-reveal.start)/reveal.duration):1;
    if(elapsed>=1)reveal=null;
    const shown=elapsed*track.total,lines=[];
    const scrub=!!selectedPart&&s.fraction!=null;
    let endOverlap=false;
    for(const part of track.parts){
      const {dot,i,v,start,len}=part, active=selectedPart===part;
      if(start>shown+.01)break;
      if(dot){
        if(!s.shift){
          const end=elapsed>=1&&dist(dot,track.end)/cam.k<24;
          endOverlap||=end;
          markers.push({key:'s'+i,stop:part,...point(dot),end,active,
            opacity:1,rank:active?95:38});
        }
      }else if(len){
        const f=(shown-start)/len;
        const line=f>=1?(part.line||(part.line=outline(part.path))):outline(partial(part,f));
        lines.push({line,active,gap:v.k==='gap'});
      }
    }
    c.save(); c.lineJoin='round'; c.lineCap='round';
    const k=cam.k,o=point(track.o);
    c.translate(o.x,o.y);c.scale(1/k,1/k);
    lines.sort((a,b)=>a.active-b.active);
    for(const under of [true,false]){
      for(const {line,active,gap} of lines){
        c.setLineDash(gap?[1.5*k,6*k]:[]);
        c.globalAlpha=selectedPart&&!active ? .45 : 1;
        c.lineWidth=k*(under?(gap?6:8):(gap?3:4));
        c.strokeStyle=under?'rgba(26,21,32,.66)':gap?(active?'#ffb8ad':'#ff817b'):
          (active?'#fff1cf':'#e8cb90');
        c.stroke(line);
      }
    }
    c.restore();
    if(s.shift&&s.view==='list'){
      markers.push(...mapPins(t));
    }else if(s.shift){
      const p=selected();
      if(p)markers.push(pinFor([p],false));
    }else if(scrub){
      if(selectedPart.v.k==='gap')selectedPart.path.forEach(p=>{
        glow(p,6,'#ffb8ad');
        const {x,y}=point(p);
        c.save();c.strokeStyle='#ffb8ad';c.lineWidth=2;
        c.beginPath();c.arc(x,y,18,0,Math.PI*2);c.stroke();c.restore();
      });
      else if(!selectedPart.dot){
        const p=partial(selectedPart,s.fraction).at(-1);
        if(p)glow(p,10);
      }
      else {
        const {x,y}=point(selectedPart.dot);
        c.save();c.strokeStyle='#fff';c.lineWidth=2;c.beginPath();c.arc(x,y,21,0,2*Math.PI);c.stroke();c.restore();
      }
    }else if(!endOverlap&&elapsed===1)glow(track.end,5);
  }
  function hitTrack(at){
    if(s.shift||!track)return -1;
    let best=-1, radius=12;
    for(const part of track.parts){
      const p=part.path.map(point);
      for(let j=1;j<p.length;j++){
        const a=p[j-1],b=p[j],dx=b.x-a.x,dy=b.y-a.y;
        const t=unit(((at.x-a.x)*dx+(at.y-a.y)*dy)/(dx*dx+dy*dy||1));
        const d=dist(at,{x:a.x+t*dx,y:a.y+t*dy});
        if(d<radius){radius=d;best=part.i}
      }
    }
    return best;
  }
  function textWidth(text,pill=false){
    const key=(pill?'p':'n')+text;
    if(widths.has(key))return widths.get(key);
    ruler.font=(pill?'700 15.5px':'600 12px')+' LcManrope, Manrope, sans-serif';
    const w=Math.ceil(ruler.measureText(text).width);
    widths.set(key,w);return w;
  }
  function pinFor(group,active){
    const p=group[0],many=group.length>1,hidden=group.some(item=>s.hidden.has(item.id));
    const pending=hidden&&group.some(item=>s.hidden.has(item.id)&&s.requests?.has(item.id));
    const online=group.some(item=>item.online);
    const at=group.reduce((sum,v)=>({x:sum.x+v.x/group.length,y:sum.y+v.y/group.length}),{x:0,y:0});
    return {key:(many?'g':'p')+group.map(v=>v.id).join('-'),group,many,hidden,pending,active,online,
      ...point(at),at,name:many?'':p.name,rank:active?99:pending?75:hidden?70:online?60:40,
      opacity:s.view==='card'&&!s.shift&&!active ? .45 : 1,
      width:active?Math.min(s.w-10,textWidth(p.name,true)+64):many?44:40};
  }
  /* Транзитивные группы. Выбранная метка всегда отдельная и лежит выше группы. */
  function groupPins(points){
    const groups=[];
    for(const p of points){
      const group=[p];
      for(let i=groups.length-1;i>=0;i--){
        if(groups[i].some(v=>dist(v,p)<36*cam.k))group.push(...groups.splice(i,1)[0]);
      }
      groups.push(group);
    }
    return groups.map(g=>pinFor(g.sort((a,b)=>a.id-b.id),false));
  }
  function labelLayout(marks){
    const box=bounds(),occupied=[];
    for(const mark of marks){
      const game=mark.many&&mark.hidden;
      if(mark.pending&&!mark.many&&!mark.active){
        // Если справа вплотную стоит другая метка, переносим значок к левому краю.
        const free=side=>marks.every(m=>m===mark||m.leaving||
          Math.hypot(Math.max(0,Math.abs(m.x-mark.x-side*17)-Math.max(0,m.width/2-22)),
            m.y-mark.y+17)>35);
        mark.exitLeft=!free(1)&&free(-1);
      }
      occupied.push([mark.x-mark.width/2-(game||mark.exitLeft?11:3),mark.y-(game||mark.pending?34:24),
        mark.x+mark.width/2+(mark.pending&&!mark.exitLeft?12:3),mark.y+23]);
    }
    occupied.push([s.w-70,box.top-6,s.w-10,box.top+103]);
    if(s.loading==='missed')occupied.push([box.x-116,box.top-6,box.x+100,box.top+53]);
    if(!s.tablet)occupied.push([10,box.top-6,70,box.top+54]);
    for(const m of marks.slice().sort((a,b)=>b.rank-a.rank)){
      if(m.many||m.active||m.leaving)continue;
      const w=textWidth(m.name)/2+1;
      const a=m.x-w,b=m.x+w,y=m.y+24,z=y+16;
      const show=a>(s.tablet?396:0)&&b<s.w&&y>box.top-5&&z<box.bottom-1&&
        !occupied.some(([l,t,r,d])=>a<r&&l<b&&y<d&&t<z);
      m.label=!!(show||m.fanned);
      if(m.label)occupied.push([a-2,y-2,b+2,z+2]);
    }
  }
  function mapPins(t){
    if(s.view==='entry')return [];
    const marks=[],others=[],spread=[];
    for(const p of people()){
      if(s.view==='card'&&p.id===s.id)marks.push(pinFor([p],true));
      else if(fan?.ids.includes(p.id))spread.push(p);
      else others.push(p);
    }
    const pill=marks[0];
    for(const m of groupPins(others)){
      if(pill&&Math.abs(m.x-pill.x)<pill.width/2+(m.hidden?26:0)&&Math.abs(m.y-pill.y)<(m.hidden?54:22)){
        if(!m.hidden)continue;
        // Запрос или режим соседа не должен исчезать под капсулой выбранного.
        // Как в веере, линия указывает на точку, сама координата остаётся прежней.
        const from=m.y;
        m.y=pill.y+(pill.y-bounds().top>108?-72:72);
        c.save();c.strokeStyle=s.light?'#251d3680':'#f5f0e29e';c.lineWidth=1.5;
        c.beginPath();c.moveTo(m.x,from);c.lineTo(m.x,m.y);c.stroke();c.restore();inked=true;
      }
      marks.push(m);
    }
    // При возврате в список капсула складывается даже на месте группы.
    if(returnPin){
      const {id,start,duration}=returnPin;
      const group=marks.find(m=>m.many&&m.group.some(p=>p.id===id));
      const p=group?.group.find(p=>p.id===id);
      if(!p||t-start>=duration)returnPin=null;
      else{
        const old=pinFor([p],false);
        old.rank=99;old.leaving=true;old.opacity=0;
        marks.push(old);
      }
    }
    if(fan&&spread.length){
      const center=point(fan.at),b=bounds(),n=spread.length;
      const u=unit((t-fan.start)/fan.duration);
      const phase=fan.fold?1-motion(u,.28):motion(u,.32);
      const rx=Math.min(105,b.w*.25),ry=Math.min(100,b.h*.295);
      c.save();c.strokeStyle=s.light?'#251d3680':'#f5f0e29e';c.lineWidth=1.5;
      for(let i=0;i<n;i++){
        const mark=pinFor([spread[i]],false),a=(n===2?0:-Math.PI/2)+2*Math.PI*i/n;
        mark.x=center.x+Math.cos(a)*rx*phase;
        mark.y=center.y+Math.sin(a)*ry*phase;
        mark.rank+=20;mark.fanned=true;
        const tEnd=unit(1-(i===0?43:20)/Math.max(1,dist(center,mark)));
        c.beginPath();c.moveTo(center.x,center.y);
        c.lineTo(mix(center.x,mark.x,tEnd),mix(center.y,mark.y,tEnd));c.stroke();
        marks.push(mark);
      }
      c.restore();glow(fan.at,4);
      if(u===1&&fan.fold){fan=null;request()}
    }
    labelLayout(marks);return marks;
  }

  function emerge(anchor,i,fromPill){
    if(!anchor.animate)return;
    const duration=(s.reduced?200:fromPill?450:initial?150:210);
    const delay=s.reduced||!initial?0:Math.min(i*20,100);
    const frames=s.reduced||fromPill?[{opacity:0},{opacity:1}]:
      [{opacity:0,scale:'.6'},{opacity:1,scale:'1'}];
    anchor.animate(frames,{duration,delay,fill:'backwards',easing:'cubic-bezier(.2,.8,.2,1)'});
  }
  function newMark(m,i){
    const anchor=create('div','map-anchor',pins),button=create('button',m.stop?'stop':'pin',anchor);
    button.type='button';button.dataset.mapKey=m.key;
    const obj={anchor,button};
    if(!m.stop){
      obj.face=create('span','pin-face',button);
      obj.code=create('b','pin-icon',obj.face);
      obj.pill=create('span','pin-label',obj.face);
      obj.name=create('span','pin-name',anchor);obj.name.setAttribute('aria-hidden','true');
    }
    nodes.set(m.key,obj);
    if(!fingers.size||m.active)emerge(anchor,i,m.active);
    return obj;
  }
  function badge(n,kind,show){
    if(!show){n[kind]?.remove();n[kind]=null;return}
    if(n[kind])return;
    const b=n[kind]=create('span','pin-badge lc-pin-'+kind,n.button);
    b.setAttribute('aria-hidden','true');
    b.innerHTML=api.icon(kind,15);
  }
  function pinDescription(p){
    const mode=s.hidden.has(p.id)?', режим тетриса'+(s.requests?.has(p.id)?', просит снять режим':''):'';
    return p.name+mode+(p.online?', в сети':', не в сети');
  }
  function render(marks){
    const visible=new Set(),box=bounds();
    marks.forEach((m,i)=>{
      const {x,y,key}=m;
      if(x< -180||x>s.w+180||y< -90||y>s.h+90)return;
      visible.add(key);
      const n=nodes.get(key)||newMark(m,i);
      const {anchor,button}=n, style=anchor.style;
      if(n.model?.fanned&&m.active&&!s.reduced){
        const dx=n.model.x-x,dy=n.model.y-y;
        anchor.animate?.([{translate:dx+'px '+dy+'px'},{translate:'0px 0px'}],
          {duration:450,easing:'cubic-bezier(.2,.8,.2,1)'});
      }
      n.model=m;
      const covered=s.tablet&&!m.stop&&!m.active&&
        (x<418||x>s.w-20||y<box.top+19||y>box.bottom-8||
          (x>s.w-98&&y<box.top+131)||
          (s.loading==='missed'&&Math.abs(x-box.x+24)<118&&y<box.top+78));
      if(n.covered!==covered){n.covered=covered;anchor.hidden=covered}
      const inert=covered||!!m.leaving||x<box.left||x>s.w||y<box.top||y>box.bottom||
        (!s.tablet&&s.top===box.top);
      if(n.inert!==inert){
        n.inert=inert;button.tabIndex=inert?-1:0;
        button.setAttribute('aria-hidden',String(inert));
        button.style.pointerEvents=m.leaving?'none':'';
      }
      const pos='translate3d('+x.toFixed(2)+'px,'+y.toFixed(2)+'px,0)';
      if(n.pos!==pos){style.transform=pos;n.pos=pos}
      if(n.rank!==m.rank){style.zIndex=m.rank;n.rank=m.rank}
      if(n.opacity!==m.opacity){
        if(n.opacity!=null)style.transition='opacity '+(s.reduced?200:260)+'ms';
        style.opacity=m.leaving?'0':'1';n.opacity=m.opacity;
        style.setProperty('--lc-pin-alpha',m.opacity);
      }
      if(m.stop){
        const {v,i}=m.stop,stamp=[s.op,i,v.n,v.k,v.from,v.to,v.label,m.end,m.active].join('/');
        if(n.stamp!==stamp){
          n.stamp=stamp;button.className='lc-stop'+(v.k==='order'?' lc-stop-order':'')+
            (m.active?' lc-stop-picked':'')+(m.end?' lc-stop-end':'');
          button.textContent=v.n;button.dataset.segment=i;
          button.setAttribute('aria-label',(v.label||{stop:'Остановка',visit:'Стоянка',order:'Заказ',base:'База'}[v.k])+' · '+v.from+'–'+v.to);
          button.setAttribute('aria-pressed',String(m.active));
        }
      }else{
        const p=m.group[0],description=m.group.map(pinDescription).join('. '),
          stamp=[description,m.active,m.width,m.exitLeft].join('/');
        if(n.stamp!==stamp){
          n.stamp=stamp;
          const icon=m.hidden?'game':p.device?'tablet':p.group==='STAR'?'star':null;
          const cls='lc-pin'+(m.online?'':' lc-pin-off')+(m.hidden?' lc-pin-hidden':'')+
            (m.pending?' lc-pin-request':'')+(m.exitLeft?' lc-pin-request-left':'')+
            (m.many?' lc-pin-group':'')+(m.active?' lc-pin-selected':'');
          badge(n,'game',m.many&&m.hidden);
          badge(n,'exit',m.pending);
          const old=n.code.innerHTML;
          if(m.many)n.code.textContent=String(m.group.length);
          else if(icon)n.code.innerHTML=api.icon(icon,icon==='game'?21:19);
          else n.code.textContent=p.group;
          if(old&&old!==n.code.innerHTML)n.code.animate?.([{opacity:0},{opacity:1}],{duration:200});
          n.pill.textContent=n.name.textContent=m.name;
          button.style.setProperty('--lc-pill',m.width+'px');
          if(m.active&&!button.classList.contains('lc-pin-selected')&&!s.reduced&&n.pos===pos&&!old){
            button.className=cls.replace(' lc-pin-selected','');
            button.getBoundingClientRect();
          }
          button.className=cls;
          if(!m.many)button.dataset.person=p.id;
          button.setAttribute('aria-label',m.many?'Группа, '+m.group.length+'. '+description:description);
          button.setAttribute('aria-pressed',String(m.active));
        }
        if(n.label!==!!m.label){n.name.style.opacity=m.label?'var(--lc-pin-alpha)':'0';n.label=!!m.label}
      }
    });
    for(const [key,n] of nodes)if(!visible.has(key)){
      n.anchor.remove();nodes.delete(key);
    }
    initial=false;
  }
  function paint(t){
    if(dirty)paintMap();
    const ratio=Math.min(window.devicePixelRatio||1,s.tablet?2:3),iw=Math.round(s.w*ratio),ih=Math.round(s.h*ratio);
    if(ink.width!==iw||ink.height!==ih){ink.width=iw;ink.height=ih}
    c.setTransform(iw/s.w,0,0,ih/s.h,0,0);
    if(inked||track||fan)c.clearRect(0,0,s.w,s.h);
    inked=!!(track||fan);
    if(routing()&&(s.view!=='list'||track?.all.length)){
      const marks=[];paintTrack(t,marks);
      if(!track?.all.length&&!s.day&&selected())marks.push(pinFor([selected()],true));
      render(marks);
    }else render(mapPins(t));
  }
  function request(){
    if(!destroyed&&!frame)frame=requestAnimationFrame(loop);
  }
  function loop(t){
    frame=0;
    if(destroyed||!s||!cam)return;
    if(returnPin&&(t>=returnPin.start+returnPin.duration||s.view!=='list'))returnPin=null;
    updateLive(t);advance(t);paint(t);
    if(flight||coast||liveTween||reveal||returnPin||(fan&&t<fan.start+fan.duration))request();
  }
  function echo(id,marked){
    if(s.reduced)return;
    const n=nodes.get('p'+id)||[...nodes.values()].find(n=>n.model.group?.some(p=>p.id===id));
    if(!n||!n.anchor.animate||marked.has(n))return;
    marked.add(n);
    const ring=create('i','map-echo',n.anchor);
    if(s.hidden.has(id))ring.classList.add('lc-map-echo-hidden');
    const animation=ring.animate([{transform:'scale(1)',opacity:.85},{transform:'scale(1.85)',opacity:0}],
      {duration:900,easing:'ease-out'});
    animation.onfinish=()=>ring.remove();
  }
  // Новая точка: метка едет к ней 1200 мс от того места, где её видно, и даёт одно кольцо.
  function travel(){
    const points=[],marked=new Set(),here=new Set();
    for(const p of s.people){
      if(!Number.isFinite(p.x)||!Number.isFinite(p.y))continue;
      here.add(p.id);
      const was=positions.get(p.id),goal=liveTween?.points.find(q=>q.id===p.id)||was;
      if(!was){positions.set(p.id,{x:p.x,y:p.y});continue}
      const from={...was};
      if(dist(goal,p)<.5){if(goal!==was)points.push({id:p.id,x:p.x,y:p.y,from});continue}
      points.push({id:p.id,x:p.x,y:p.y,from});echo(p.id,marked);
      if(s.reduced)nodes.get('p'+p.id)?.anchor.animate?.([{opacity:0},{opacity:1}],{duration:200});
    }
    for(const id of [...positions.keys()])if(!here.has(id))positions.delete(id);
    liveTween=points.length?{points,start:now(),duration:s.reduced?0:1200}:null;
  }
  function updateLive(t){
    if(!liveTween)return;
    const {points,start,duration}=liveTween,u=duration?unit((t-start)/duration):1;
    const f=u*u*(3-2*u);
    for(const {id,from,x,y} of points){
      const old=positions.get(id)||from,next={x:mix(from.x,x,f),y:mix(from.y,y,f)};
      positions.set(id,next);
      if(s.view==='card'&&id===s.id&&!manual&&!fingers.size&&!routing()){
        // Сохраняем выбранный ракурс, пока человек движется между опросами.
        const view=flight?.to||cam;
        const dest=constrain({x:view.x+next.x-old.x,y:view.y+next.y-old.y,k:view.k});
        if(flight)flight.to=dest;
        else place(dest);
      }
    }
    if(u>=1)liveTween=null;
  }
  function toggleFan(mark){
    api.haptic('light');
    manual=true;fan=null;
    const near=mark.group.every(p=>dist(p,mark.at)<47);
    if(near){
      const ids=mark.group.map(p=>p.id);
      fan={ids,at:mark.at,start:now(),duration:s.reduced?1:450,fold:false};
      animateTo(aim(mark.at,Math.min(cam.k,1.45)));
    }else{
      const b=bounds(),a=limits(mark.group);
      const k=Math.max(.56,a.w/(b.w*.52),a.h/(b.h*.53));
      animateTo(aim(a,Math.min(k,cam.k*.56)));
    }
    request();
  }
  function dismiss(){
    if(!fan)return false;
    if(s.reduced||fan.fold)fan=null;
    else fan={...fan,fold:true,start:now(),duration:250};
    request();return true;
  }
  function fit(){
    s=api.state();manual=false;focus='auto';fan=null;
    animateTo(target());request();
  }
  function zoom(){
    s=api.state();manual=false;focus='close';fan=null;
    const p=selected();
    animateTo(p?aim(p,.64):target());request();
  }
  function update(mode='state'){
    if(destroyed)return;
    const prev=s;s={...api.state()};
    const changed=prev&&(s.w!==prev.w||s.h!==prev.h);
    const reset=!prev||mode==='reset',rotate=changed&&!reset;
    const kind=s.satellite?'satellite':s.light?'light':'dark';
    if(reset||rotate){
      clearTimeout(tapTimer);tap=null;fingers.clear();press=null;fan=null;
      flight=coast=null;returnPin=null;dirty=true;
      el.classList.remove('lc-map-moving');
      fade?.remove();fade=null;
    }
    if(reset){
      manual=false;liveTween=null;positions.clear();
      for(const n of nodes.values())n.anchor.remove();
      nodes.clear();initial=true;
    }
    if(kind!==mapType){
      if(!sheet||s.satellite!==(mapType==='satellite'))chart(s.satellite?'satellite':'scheme');
      else base.animate?.([{opacity:.2},{opacity:1}],{duration:s.reduced?200:350,easing:'ease-out'});
      dirty=true;mapType=kind;
    }
    el.classList.toggle('lc-map-light',s.light);
    el.classList.toggle('lc-map-sat',s.satellite);
    el.classList.toggle('lc-map-reduce',s.reduced);
    const routeChanged=reset||mode==='day'||routing()!==(prev.view==='route'||prev.shift)||
      (routing()&&s.route!==prev.route);
    if(routeChanged){
      if(mode==='day'&&!reset)snapshot(s.reduced?200:250);
      const had=!!track;
      track=routing()?readTrack(s.route):null;
      reveal=track&&!s.reduced&&mode!=='day'&&!(mode==='data'&&had)&&s.segment<0?
        {start:now(),duration:900}:null;
      if(mode==='day'||reset)initial=true;
    }
    if(mode==='scrub'||mode==='segment'||s.reduced)reveal=null;
    if(mode==='scrub'&&s.fraction!=null&&focus==='piece'&&!manual){
      focus='auto';animateTo(target(),false,225);
    }
    if(reset||mode==='view'||mode==='day'||mode==='segment'){
      clearTimeout(tapTimer);tap=null;
      returnPin=!reset&&!s.reduced&&prev.view==='card'&&s.view==='list'&&nodes.has('p'+prev.id)?
        {id:prev.id,start:now(),duration:260}:null;
      fan=null;manual=false;
      focus=s.segment>=0&&s.fraction==null&&s.view==='route'?'piece':'auto';
      if(mode==='view'&&prev?.view==='entry')initial=true;
      animateTo(target(),reset,mode==='day'?300:450);
    }else if(rotate){
      // Прежний центр остаётся в свободной области.
      if(manual)place(aim(world(bounds(prev),cam,prev),cam.k,bounds()));
      else place(target());
    }else if(mode==='first'){
      // Люди пришли после карты: кадр по ним, если карту ещё не трогали.
      initial=true;
      if(!manual&&!fingers.size)animateTo(target());
    }else if(mode==='resize'&&!manual&&!fingers.size){
      animateTo(target());
    }else if(s.reduced&&flight){
      place(flight.to);flight=null;coast=null;
    }
    if(!reset)travel();
    if(reset||rotate)paint(now());
    if(!reset||reveal)request();
  }

  /* Pointer capture у самой карты. Перемещение метки во время касания
     не меняет человека, которого выбрали в начале жеста. */
  let press=null,gesture=null,tap=null,tapTimer=0,lastDouble=-Infinity;
  function local(e){
    const rect=el.getBoundingClientRect();
    return {x:e.clientX-rect.left,y:e.clientY-rect.top};
  }
  function takeCamera(){
    manual=true;flight=coast=null;
    clearTimeout(tapTimer);tap=null;
  }
  function centerFinger(){
    const [a,b]=fingers.values();
    return b?{x:(a.x+b.x)/2,y:(a.y+b.y)/2,length:Math.max(4,dist(a,b))}:{...a,length:0};
  }
  function startGesture(){
    const at=centerFinger();
    gesture={at,anchor:world(at),k:cam.k,last:at,time:now(),vx:0,vy:0};
  }
  function activate(mark){
    if(mark.stop){api.pick(s.segment===mark.stop.i?-1:mark.stop.i);return}
    if(mark.many){toggleFan(mark);return}
    fan=null;request();api.select(mark.group[0].id);
  }
  function stepZoom(at,factor,smooth){
    takeCamera();fan=null;
    const k=constrain({...cam,k:cam.k*factor}).k;
    const next=aim(world(at),k,at);
    if(smooth)animateTo(next,false,350);
    else place(next);
    request();
  }
  function blank(at){
    if(dismiss())return;
    if(tap&&now()-tap.time<270&&dist(at,tap.at)<32){
      clearTimeout(tapTimer);tap=null;lastDouble=now();stepZoom(at,.53,true);return;
    }
    const i=hitTrack(at);
    if(i>=0){api.pick(s.segment===i?-1:i);return}
    tap={time:now(),at};
    tapTimer=setTimeout(()=>{if(!tap)return;tap=null;api.blank()},265);
  }
  function down(e){
    if(!cam||e.button!==0||s.view==='entry')return;
    if(!fingers.size&&api.intercept()){e.preventDefault();return}
    e.preventDefault();
    const at=local(e);
    fingers.set(e.pointerId,at);
    el.setPointerCapture?.(e.pointerId);
    if(fingers.size===1){
      const key=e.target.closest('[data-map-key]')?.dataset.mapKey;
      const n=nodes.get(key);
      press={at,mark:n?.model,anchor:n?.anchor,moved:false,pinch:false};
      press.anchor?.classList.add('lc-pressed');
      if(flight||coast){takeCamera()}
      clearTimeout(tapTimer);
    }else{
      press.pinch=true;press.moved=true;
      press.anchor?.classList.remove('lc-pressed');
      takeCamera();fan=null;
    }
    startGesture();
  }
  function move(e){
    if(!press||!fingers.has(e.pointerId))return;
    fingers.set(e.pointerId,local(e));
    const at=centerFinger(),g=gesture;
    if(!press.moved&&dist(at,press.at)<4)return;
    if(!press.moved){
      press.moved=true;press.anchor?.classList.remove('lc-pressed');
      takeCamera();el.classList.add('lc-map-moving');
    }
    const t=now(),dt=Math.max(1,t-g.time)/1000;
    const alpha=1-Math.exp(-dt*38);
    g.vx=mix(g.vx,(at.x-g.last.x)/dt,alpha);
    g.vy=mix(g.vy,(at.y-g.last.y)/dt,alpha);
    g.time=t;g.last=at;
    const k=constrain({...cam,k:at.length?g.k*g.at.length/at.length:g.k}).k;
    place(aim(g.anchor,k,at));request();
  }
  function up(e){
    if(!fingers.has(e.pointerId)||!press)return;
    const cancelled=e.type!=='pointerup';
    if(cancelled)press.moved=true;
    const at=fingers.get(e.pointerId);
    fingers.delete(e.pointerId);
    if(fingers.size){startGesture();return}
    const g=gesture,p=press;gesture=press=null;
    p.anchor?.classList.remove('lc-pressed');el.classList.remove('lc-map-moving');
    dirty=true;request();
    if(!p.moved){
      if(p.mark)activate(p.mark);else blank(at);
    }else if(!cancelled&&!p.pinch&&!s.reduced&&now()-g.time<80){
      const v=Math.hypot(g.vx,g.vy);
      if(v>160){
        const k=Math.min(1,2700/v);
        coast={vx:g.vx*k,vy:g.vy*k,last:now()};request();
      }
    }
  }
  listen(el,'pointerdown',down);listen(el,'pointermove',move);
  listen(el,'pointerup',up);listen(el,'pointercancel',up);listen(el,'lostpointercapture',up);
  listen(el,'click',e=>{
    if(e.detail!==0)return;
    const key=e.target.closest('[data-map-key]')?.dataset.mapKey;
    if(key&&nodes.has(key)&&!api.intercept())activate(nodes.get(key).model);
  });
  listen(el,'dblclick',e=>{
    e.preventDefault();
    if(now()-lastDouble<300||e.target.closest('button')||api.intercept())return;
    clearTimeout(tapTimer);tap=null;stepZoom(local(e),.53,true);
  });
  listen(el,'wheel',e=>{
    if(!cam||s.view==='entry')return;
    e.preventDefault();
    if(api.intercept())return;
    const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?s.h:1);
    stepZoom(local(e),Math.exp(clamp(delta*(e.ctrlKey ? .009 : .002),-.52,.52)),false);
  },{passive:false});
  listen(el,'keydown',e=>{
    const dir={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[e.key];
    if(dir){
      e.preventDefault();takeCamera();
      place({x:cam.x+dir[0]*cam.k*38,y:cam.y+dir[1]*cam.k*38,k:cam.k});request();
    }else if(['+','=','-','_'].includes(e.key)){
      e.preventDefault();stepZoom(bounds(),e.key==='-'||e.key==='_'?1.4:.72,true);
    }else if(e.key==='Home'){e.preventDefault();fit()}
  });
  document.fonts?.ready.then(()=>{widths.clear();request()});
  function destroy(){
    if(cam)lastView={...cam};
    destroyed=true;controller.abort();clearTimeout(tail);clearTimeout(tapTimer);past?.destroy();sheet?.destroy();
    cancelAnimationFrame(frame);fingers.clear();nodes.clear();el.replaceChildren();
  }
  return {update,fit,zoom,dismiss,destroy,touched:()=>fingers.size>0};
}
/* Экран локатора: шторка, список, карточка, меню карты, опрос. Один на STAR и оператора, телефон и планшет. */
const SHIFT=4*36e5, POLL=10000, MONTHS='янв фев мар апр мая июн июл авг сен окт ноя дек'.split(' ');
const two=n=>String(n).padStart(2,'0');
// Сервер пишет время по UTC, иногда без пояса и с пробелом вместо «T»
const when=s=>{
 let t=String(s||'').trim().replace(' ','T');
 if(!t)return NaN;
 if(!/(Z|[+-]\d\d:?\d\d)$/i.test(t))t+='Z';
 return Date.parse(t);
};
// часы Дубая
const hm=at=>{const d=new Date(at+SHIFT);return Number.isFinite(at)?two(d.getUTCHours())+':'+two(d.getUTCMinutes()):''};
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const plural=(n,one,few,many)=>{const a=n%10,b=n%100;return n+' '+(b>10&&b<20?many:a===1?one:a>1&&a<5?few:many)};
// Помним между открытиями только слой карты и сколько строк было в группах — под них встаёт заготовка списка.
let lastLayer=false;
const shapes={
 read(role){try{const a=JSON.parse(localStorage.getItem('loc_shape_'+role));if(Array.isArray(a)&&a.length&&a.every(n=>n>0&&n<40))return a.slice(0,20)}catch{}return role==='oper'?[2,2,2,2,2]:[1,2,2,2,2,2]},
 save(role,a){try{localStorage.setItem('loc_shape_'+role,JSON.stringify(a))}catch{}}
};

/*
 * o: host — куда встать, role — 'star' | 'oper', light() — светлая ли тема, who — чью карточку открыть сразу,
 * from — из чего вырасти, load() — точки, route(имя, день) — маршрут, command(имя, ввести, период), decide(запрос, снять),
 * board(просьбы) — свежие просьбы страницы, closed() — экран закрыт.
 */
function openLocator(o){
'use strict';
const op=o.role==='oper', host=document.createElement('div'), shadow=host.attachShadow({mode:'open'});
host.className='ambar-loc';
shadow.innerHTML='<style>'+LOCATOR_CSS+'</style>'+LOCATOR_HTML;
o.host.append(host);
const life=new AbortController(), on=(t,type,fn,opts)=>t.addEventListener(type,fn,{...opts,signal:life.signal});
const root=shadow.querySelector('#ambar-locator');
const $=id=>root.querySelector('#'+id), all=(q,node=root)=>[...node.querySelectorAll(q)];
const phone=$('phone'), panel=$('panel'), pane=$('paneSkin'), inner=$('inner'), scroll=$('scroll'), grip=$('grip');
const tools=$('tools'), tabs=$('tabs'), pop=$('timePop'), rail=$('dayRail');
const clamp=(n,min,max)=>Math.max(min,Math.min(n,max)), px=n=>n+'px';
const calm=matchMedia('(prefers-reduced-motion: reduce)');
const ui={w:0,h:0,ceil:16,floor:20,tablet:false,wide:false,op,light:!!o.light(),satellite:lastLayer,reduced:calm.matches,
 view:'list',top:0,id:null,tab:0,level:1,day:0,calendar:false,segment:-1,fraction:null,line:null,
 hidden:new Set(),requests:new Set(),modeFilter:'',district:'',intervals:false,menu:false,routeLoad:'',collapsed:false,
 loading:'pending',positions:[0,0,0]};
let gone=false, people=[], day='', skew=0, lastOk=0, direct=null;
let runSheet,tabMotion,toolMotion,drag,coast,toast;
const clockNow=()=>Date.now()+skew;
// Часы экрана: закрыли — ни одни не остаются
const timers=new Set(),drop=t=>{timers.delete(t);clearTimeout(t)};
function later(f,ms){const t=setTimeout(()=>{timers.delete(t);f()},ms);timers.add(t);return t}
if(/Android/.test(navigator.userAgent)&&(navigator.deviceMemory||8)<=4)root.classList.add('is-lite');
// Фокус — для клавиатуры и программы чтения: не уходит на страницу под локатором и не пропадает вместе с убранной кнопкой
const live=n=>!!n?.isConnected&&n.getClientRects().length>0&&!n.disabled&&!n.closest('[inert]')&&getComputedStyle(n).visibility!=='hidden';
const stops=()=>all('button,[tabindex="0"]',phone).filter(n=>n.tabIndex>=0&&live(n));
const focusOn=n=>n.focus({preventScroll:true});
function hold(held,next){
 const now=shadow.activeElement;
 if(!held||held===phone||now&&now!==phone&&live(now))return;
 focusOn(live(next)?next:panel);
}

/* ── люди ── */
const driver=p=>p&&!p.senior&&!p.device;
const visible=()=>people.filter(p=>!op||driver(p));
const selected=()=>ui.id==null?null:people.find(p=>p.id===ui.id);
const hasList=()=>ui.view==='list'||ui.tablet&&ui.view!=='entry';
const isHidden=p=>driver(p)&&ui.hidden.has(p.id);
const requesting=p=>isHidden(p)&&ui.requests.has(p.id);
const byMode=key=>visible().filter(key==='requests'?requesting:isHidden);
const pool=()=>ui.modeFilter?byMode(ui.modeFilter):visible().filter(p=>!ui.district||p.group===ui.district);
const lined=()=>ui.line!=null&&ui.view!=='route';
let beforeMode=null;
function mapPeople(){
 if(['failed','pending'].includes(ui.loading))return [];
 const a=pool(),p=selected();
 // После снятия режима карточка остаётся открытой до явного возврата.
 return p&&!a.includes(p)?a.concat(p):a;
}
const book=new Map(), modes=createModeState();
let serial=0;
function personOf(key){
 let p=book.get(key);
 if(!p)book.set(key,p={id:serial++,key,name:'',group:'',off:'never'});
 return p;
}
function fill(p,r){
 const has=!!r.has&&Number.isFinite(r.lat)&&Number.isFinite(r.lon),at=has?project15(r.lat,r.lon):null;
 const left=Number(r.left)||0;
 p.ghost=false;
 Object.assign(p,{name:String(r.driver),senior:!!r.senior,device:!!r.device,
  group:r.senior?'STAR':r.device?'Устройства':r.code||'—',district:r.senior||r.device?'':r.name||'',
  role:r.senior?'менеджер панели':'',operator:r.operator||'',online:!!r.online,still:r.still||0,stood:hm(when(r.since||r.at)),
  left:left>0&&left<=4320?left:null,age:has&&r.age!=null?Math.max(0,r.age):null,
  orders:Number.isFinite(r.orders)?r.orders:null,done:Number.isFinite(r.done)?r.done:null,x:at?.x,y:at?.y,off:'',off_at:''});
 if(p.online)return;
 // Выключил сам или вышел срок — по сигналу телеграма; иначе последняя точка за сегодня, если она была.
 if(r.off_at){p.off=r.off_why==='expired'?'expired':'self';p.off_at=hm(when(r.off_at))}
 else if(has&&r.day&&r.day===day&&p.age!=null){p.off='last';p.off_at=hm(when(r.at))}
 else p.off='never';
}
function takeModes(rows){
 for(const [key,m] of rows){
  if(!m)continue;                      // не прочитали — остаётся то, что знали
  try{modes.apply([{driverId:key,revision:m.rev,periodId:m.period||null,requestId:m.req||null,since:m.since||'',asked:m.asked||'',canChange:true,canDecide:true}])}catch{}
 }
 const active=new Set(),asks=new Set();
 for(const p of people){
  const row=driver(p)&&modes.read(p.key);
  if(row?.periodId)active.add(p.id);
  if(row?.requestId)asks.add(p.id);
 }
 ui.hidden=active;ui.requests=asks;
}
function take(data){
 const rows=(data?.drivers||[]).filter(r=>r&&r.driver),seen=new Map(),list=[],mode=[];
 day=data?.day||day||new Date(Date.now()+SHIFT).toISOString().slice(0,10);
 const timed=rows.find(r=>r.age!=null&&Number.isFinite(when(r.at)));
 if(timed)skew=when(timed.at)+timed.age*1000-Date.now();
 for(const r of rows){
  const name=(r.senior?'s':r.device?'d':'')+':'+r.driver,n=(seen.get(name)||0)+1;
  seen.set(name,n);
  const p=personOf(n>1?name+'#'+n:name);
  fill(p,r);list.push(p);
  if(driver(p))mode.push([p.key,r.mode]);
 }
 people=list;takeModes(mode);
 const groups=new Map();
 for(const p of visible())groups.set(p.group,(groups.get(p.group)||0)+1);
 if(groups.size)shapes.save(o.role,[...groups.values()]);
}

/* ── маршрут ── */
const routes=new Map();
const isoOf=n=>new Date(Date.parse((day||new Date(clockNow()+SHIFT).toISOString().slice(0,10))+'T00:00:00Z')-n*864e5).toISOString().slice(0,10);
// Телефон присылает точку раз в десяток секунд, между ними бывает поворот. Срезаем изломы, дорог не выдумываем.
function soften(path,times){
 for(let k=0;k<times&&path.length>2;k++){
  const next=[path[0]];
  for(let i=0;i<path.length-1;i++){
   const [a,b]=path[i],[c,d]=path[i+1];
   next.push([a+(c-a)*.25,b+(d-b)*.25],[a+(c-a)*.75,b+(d-b)*.75]);
  }
  next.push(path.at(-1));path=next;
 }
 return path;
}
function routeFrom(d){
 const at=s=>hm(when(s)),dot=a=>{const q=project15(a[0],a[1]);return [q.x,q.y]},line=d?.timeline||[];
 const total=line.reduce((n,t)=>n+(t.pts?.length||0),0),times=total>4000?0:total>1500?1:2;
 const items=line.map(t=>{
  const item={k:t.kind,from:at(t.from),to:at(t.to),min:t.min||0,ongoing:!!t.ongoing,at:t.kind+t.from};
  if(t.kind==='move')return {...item,km:t.dist_km,p:soften((t.pts||[]).map(dot),times)};
  if(t.kind==='gap')return {...item,p:[t.a,t.b].filter(Boolean).map(dot)};
  const [x,y]=dot([t.lat,t.lon]);
  return {...item,n:t.no,label:t.label||'',address:t.address||'',x,y};
 });
 if(d?.today&&d.end?.state==='moving'&&items.at(-1)?.k==='move')items.at(-1).ongoing=true;
 const s=d?.summary||{};
 return {km:s.dist_km||0,moving:s.moving_min||0,stops:s.stops||0,from:at(s.from),to:at(s.to),items};
}
const routeRec=(id,n)=>{const p=people.find(p=>p.id===id);return p&&routes.get(p.key+'|'+isoOf(n))};
function fetchRoute(id,n){
 const p=people.find(p=>p.id===id);
 if(!p)return Promise.resolve(null);
 const key=p.key+'|'+isoOf(n);
 let rec=routes.get(key);
 if(!rec){
  routes.set(key,rec={state:'pending',data:null,raw:'',at:0,wait:null});
  if(routes.size>40)routes.delete(routes.keys().next().value);
 }
 if(rec.wait)return rec.wait;
 if(rec.state==='failed')rec.state='pending';
 return rec.wait=limit(o.route(p.name,n?isoOf(n):'')).then(d=>{
  const raw=JSON.stringify(d);
  rec.changed=raw!==rec.raw;
  if(rec.changed){rec.raw=raw;rec.data=routeFrom(d)}
  rec.state='ok';rec.at=Date.now();
 },e=>{
  if(denied(e))return;
  if(rec.state!=='ok')rec.state='failed';
  rec.changed=false;
 }).then(()=>{rec.wait=null;return rec});
}
function routeOf(){
 if(ui.view!=='route')return ui.line==null?null:routeRec(ui.line,0)?.data||null;
 if(ui.id==null||op&&ui.day)return null;
 const rec=routeRec(ui.id,ui.day);
 return rec?.state==='ok'?rec.data:null;
}
// Соседний день под пальцем: есть — показываем сразу, нет — просим и пока считаем
function routeForDay(n){
 let rec=routeRec(ui.id,n);
 if(!rec||rec.state==='failed'&&!rec.wait){fetchRoute(ui.id,n);rec=routeRec(ui.id,n)}
 return {route:rec?.state==='ok'?rec.data:null,routeLoad:!rec||rec.state==='pending'?'pending':''};
}
// День открыт: берём готовый маршрут, а сегодняшний заодно перечитываем
function wantRoute(){
 const id=ui.id,n=ui.day,rec=routeRec(id,n),ready=rec?.state==='ok';
 ui.routeLoad=ready?'':'pending';
 if(ready&&(n||Date.now()-rec.at<POLL))return;
 fetchRoute(id,n).then(got=>{
  if(gone||!got||ui.view!=='route'||ui.id!==id||ui.day!==n)return;
  if(ready){if(got.changed)routeChanged();return}
  ui.routeLoad=got.state==='ok'?'':'failed';
  if(ui.calendar)return;
  updateBar();rt.update('view');layout('view');
 });
}
// Линия на экране дополнилась: вид, камера и выбранный отрезок остаются
let itemMark=null;
function routeChanged(){
 if(gone)return;
 if(hands()){later(routeChanged,150);return}
 const items=routeOf()?.items||[];
 if(ui.view==='route'&&ui.segment>=0&&itemMark){
  const at=items.findIndex(v=>v.at===itemMark);
  ui.segment=at<0?-1:at;if(at<0)ui.fraction=null;
 }
 if(ui.view==='route'&&!ui.calendar)rt.update('data');
 layout('data');
}
function snapshot(){
 return {...ui,shift:lined(),hidden:new Set(ui.hidden),requests:new Set(ui.requests),people:mapPeople(),person:selected(),route:routeOf()};
}

/* ── значки и отклик ── */
const glyphs={
 package:'<path d="m3 7 9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10m-5-17 9 5"/>',
 delivered:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
 exit:'<path d="M11 4H5v16h6m-2-8h12m-5-5 5 5-5 5"/>',
 path:'<circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M9 6h7a3 3 0 0 1 0 6H8a3 3 0 0 0 0 6h7"/>',
 zoom:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5M7 10.5h7m-3.5-3.5v7"/>',
 history:'<path d="M8 5h13M8 12h13M8 19h13M3 5h.2M3 12h.2M3 19h.2"/>',
 left:'<path d="m15 5-7 7 7 7"/>',right:'<path d="m9 5 7 7-7 7"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>',
 frame:'<path d="M3 9V5q0-2 2-2h4m6 0h4q2 0 2 2v4m0 6v4q0 2-2 2h-4m-6 0H5q-2 0-2-2v-4"/>',
 layers:'<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
 check:'<path d="m5 12 4.5 4.5L19 7"/>',
 star:'<path d="m12 2 3.2 6.5 7.1 1-5.2 5.1 1.3 7-6.4-3.4-6.4 3.4 1.3-7-5.2-5.1 7.1-1z"/>',
 game:locatorModePath,
 tablet:'<rect x="4" y="2" width="16" height="20" rx="3"/><path d="M10 19h4"/>',
 calendar:'<rect x="3" y="4.5" width="18" height="16.5" rx="4"/><path d="M3 10h18M8 3v3m8-3v3M8 14h.1m3.9 0h.1M16 14h.1M8 17.5h.1m3.9 0h.1"/>',
 locate:'<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0z"/><circle cx="12" cy="10" r="2.8"/>',
 failure:'<path d="m3 4 6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 2v16m6-14v2m0 11v3" opacity=".58"/><circle cx="15" cy="12" r="5.5"/><path d="M15 9v3.5m0 2.2v.2"/>'
};
function icon(name,size=20){
 return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(name==='game'?1.8:size>=42?1.15:name==='left'||name==='right'?2.4:2)+'" stroke-linecap="round" stroke-linejoin="round">'+(glyphs[name]||'')+'</svg>';
}
for(const [id,g,n] of [['back','left',23],['padBack','left',21],['fit','frame',18],['layers','layers',19]])$(id).innerHTML=icon(g,n);
function haptic(type='selection'){
 const t=window.Telegram?.WebApp?.HapticFeedback;
 if(!t||gone)return;
 try{
  if(type==='done')t.notificationOccurred('success');
  else if(type==='warn')t.notificationOccurred('warning');
  else if(type==='light')t.impactOccurred('light');
  else t.selectionChanged();
 }catch{}
}

/* ── подложка шторки: карта, размытая один раз на всё стекло ── */
// Два прохода с повторением крайних пикселей не дают швов на границах тайлов WebView.
const wash=$('wash'),washCanvas=wash.firstElementChild;
const washCtx=washCanvas.getContext('2d',{alpha:false,willReadFrequently:true});
let washTmp,washDead=!washCtx;
const washOff=()=>{washDead=true;wash.hidden=true};
// То же, что делают с плитками фильтры в стилях
function tone(a){
 const lim=n=>n<0?0:n>255?255:n,sat=(r,g,b,s)=>{const y=r*.213+g*.715+b*.072;return [lim(y+(r-y)*s),lim(y+(g-y)*s),lim(y+(b-y)*s)]};
 const chain=ui.satellite?[1,.92,1.04]:ui.light?[.6,1.03,.94]:[.55,1.35,.82],[s,br,co]=chain,dark=!ui.satellite&&!ui.light;
 for(let i=0;i<a.length;i+=4){
  let r=a[i],g=a[i+1],b=a[i+2];
  if(dark){
   r=255-r;g=255-g;b=255-b;
   [r,g,b]=[lim(-.574*r+1.43*g+.144*b),lim(.426*r+.43*g+.144*b),lim(.426*r+1.43*g-.856*b)];
  }
  if(s!==1)[r,g,b]=sat(r,g,b,s);
  a[i]=lim(lim(r*br)*co+127.5*(1-co));a[i+1]=lim(lim(g*br)*co+127.5*(1-co));a[i+2]=lim(lim(b*br)*co+127.5*(1-co));
 }
}
function updateWash(sheet){
 if(washDead||root.classList.contains('is-lite'))return;
 const w=Math.ceil(ui.w/10),h=Math.ceil(ui.h/10);
 if(washCanvas.width!==w||washCanvas.height!==h){
  washCanvas.width=w;washCanvas.height=h;
  washCanvas.style.width=px(w*10);washCanvas.style.height=px(h*10);
  washTmp=new Uint8ClampedArray(w*h*4);
 }
 if(!sheet.wash(washCtx,.1))return;
 let frame;
 try{frame=washCtx.getImageData(0,0,w,h)}catch{washOff();return}
 const a=frame.data;
 tone(a);
 function smooth(input,out,step,count,lines,skip){
  for(let l=0;l<lines;l++){
   for(let c=0;c<3;c++){
    const start=l*skip+c;
    let sum=input[start]*4+input[start+step]+input[start+2*step]+input[start+3*step];
    for(let i=0,k=start;i<count;i++,k+=step){
     out[k]=sum/7;
     sum+=input[start+Math.min(i+4,count-1)*step]-input[start+Math.max(i-3,0)*step];
    }
   }
  }
 }
 for(let pass=0;pass<2;pass++){smooth(a,washTmp,4,w,h,w*4);smooth(washTmp,a,w*4,h,w,4)}
 const gain=ui.light?1.04:1;
 for(let i=0;i<a.length;i+=4){
  const y=a[i]*.213+a[i+1]*.715+a[i+2]*.072;
  for(let c=0;c<3;c++)a[i+c]=gain*(y+(a[i+c]-y)*1.72);
 }
 washCtx.putImageData(frame,0,0);
 wash.hidden=false;
}

const api={updateWash,washOff,state:snapshot,icon,haptic,select:openPerson,blank:()=>{if(ui.view!=='list')back()},
 intercept(){if(ui.menu){menu(false);return true}return false},
 today:()=>isoOf(0),now(){const d=new Date(clockNow()+SHIFT);return d.getUTCHours()*60+d.getUTCMinutes()},
 routeForDay,intervals:showIntervals,day:setDay,calendar:calendarOpen,pick,scrub,retryRoute};
const map=createLocatorMap($('geography'),api),rt=createLocatorRoute($('routeBody'),rail,pop,api);
function FX(el,frames,duration=450,ease='cubic-bezier(.2,.8,.2,1)'){
 if(!el)return;
 return el.animate(ui.reduced?[{opacity:.15},{opacity:1}]:frames,{duration:ui.reduced?200:duration,easing:ease});
}
function appear(el,ms=200){return FX(el,[{opacity:0},{opacity:1}],ms,'ease-out')}
// Меняем разметку, только когда она другая: опрос раз в десять секунд ничего не перерисовывает зря.
function put_(el,html){
 if(el.lcHtml===html)return false;
 const t=document.createElement('template');
 t.innerHTML=el.lcHtml=html;
 morph(el,t.content);return true;
}
// И меняем ровно то, что изменилось: узел под пальцем, фокус и программа чтения остаются на месте.
function morph(el,from){
 const was=[...el.childNodes],now=[...from.childNodes];
 now.forEach((n,i)=>{
  const a=was[i];
  if(!a)el.append(n);
  else if(a.nodeName!==n.nodeName||a.id!==n.id||a.dataset?.id!==n.dataset?.id)a.replaceWith(n);
  else if(n.nodeType!==1){if(a.nodeValue!==n.nodeValue)a.nodeValue=n.nodeValue}
  else{
   for(const {name} of [...a.attributes])if(!n.hasAttribute(name))a.removeAttribute(name);
   for(const {name,value} of [...n.attributes])if(a.getAttribute(name)!==value)a.setAttribute(name,value);
   morph(a,n);
  }
 });
 was.slice(now.length).forEach(n=>n.remove());
}

/* ── слова ── */
function since(seconds,complete=false){
 if(seconds==null)return '—';
 if(seconds<90)return 'сейчас';
 const m=Math.floor(seconds/60);
 return m<60?m+' мин':Math.floor(m/60)+' ч'+(complete&&m%60?' '+m%60+' мин':'');
}
// Сегодня — часы, раньше — с числом: «30 дек, 23:58»
function stamp(iso){
 const at=when(iso);
 if(!Number.isFinite(at))return '';
 const d=new Date(at+SHIFT),now=new Date(clockNow()+SHIFT);
 return (d.toISOString().slice(0,10)===now.toISOString().slice(0,10)?'':d.getUTCDate()+' '+MONTHS[d.getUTCMonth()]+', ')+hm(at);
}
function status(p){
 if(!p.online){
  const reason={self:'выключил в '+p.off_at,expired:'срок трансляции вышел в '+p.off_at,last:'последняя точка в '+p.off_at,never:'сегодня не включал'}[p.off]||'';
  return [p.off==='self'?'геолокация выключена':'геопозиции не видно',reason,reason];
 }
 const term=p.left==null?'':'трансляция ещё '+(p.left>=60?Math.floor(p.left/60)+' ч':p.left+' мин');
 const still=Math.max(p.still||0,p.device?p.age||0:0);
 const idle=still>=300?'стоит на месте '+since(still,true):'';
 return ['в сети',idle||term,[idle||'в движении',term].filter(Boolean).join(' · ')];
}
const dot=p=>'<i class="lc-dot'+(p.online?'':' lc-off')+'"></i>';
const tag=p=>isHidden(p)?'<span class="lc-tag">'+icon('game',16)+(requesting(p)?'просит снять режим':'режим тетриса')+'</span>':'';
const who=p=>'<span class="lc-focus">'+esc(p.name)+'</span>'+tag(p);
const row=p=>{
 const [title,detail]=status(p);
 const count=p.orders||p.done||(p.orders??p.done),label=p.orders||p.done==null?'в пути':'сдал';
 const sub='<span class="lc-sub"><span class="'+(p.online?'lc-live':'')+'">'+title+'</span>'+(detail?((!p.online||p.still>=3600&&ui.w<=390&&driver(p))?'<br>':' · ')+detail:'')+'</span>';
 return '<button class="lc-row" data-id="'+p.id+'"'+(ui.id===p.id?' aria-current="true"':'')+'>'+dot(p)+'<span class="lc-line"><span class="lc-who'+(!p.online&&!ui.hidden.has(p.id)?' lc-dim':'')+'">'+who(p)+'</span>'+sub+(ui.line===p.id?'<span class="lc-small-shift">маршрут на карте</span>':'')+'</span>'+(driver(p)&&count!=null?'<span class="lc-count'+(p.orders?' lc-gold':'')+'">'+count+'<small>'+label+'</small></span>':'')+'</button>';
};
function group([name,list]){
 const online=list.filter(p=>p.online).length,busy=list.reduce((s,p)=>s+(p.orders||0),0),dev=list[0].device;
 const head=dev?'<span class="lc-code">'+icon('tablet',16)+'</span>Устройства':'<span class="lc-code">'+esc(name)+'</span>'+(list[0].district?'<span class="lc-district">'+esc(list[0].district)+'</span>':'');
 const info=name==='STAR'?'менеджер панели':(online?online+' в сети':dev?plural(list.length,'устройство','устройства','устройств'):plural(list.length,'водитель','водителя','водителей'))+(busy?' · '+busy+' в пути':'');
 return '<section class="lc-card"><div class="lc-head"><span class="lc-group-name">'+head+'</span><span>'+info+'</span></div>'+list.map(row).join('')+'</section>';
}
function numbers(vals,kind=''){
 const symbols={'в пути':'package','сдал':'delivered','точка':'locate'};
 return '<div class="lc-three '+kind+(vals.length===1?' lc-one':vals.length===2?' lc-pair':'')+'">'+vals.map(([v,title,c])=>'<div><b class="'+(c||'')+(v==='сейчас'?' lc-word':'')+'">'+v+'</b><span>'+(kind||!symbols[title]?'':icon(symbols[title],14))+title+'</span></div>').join('')+'</div>';
}
function tabRows(){
 const a=pool();
 return [a.filter(p=>!p.device),a.filter(p=>p.online),a.filter(p=>p.device)];
}
function countTransition(el,before){
 const now=el?.textContent;
 if(!before||before===now||!el.offsetWidth||now==='—'||before==='—')return;
 if(ui.reduced){appear(el);return}
 const old=el.cloneNode(false),r=pointOf(el);
 old.textContent=before;
 old.setAttribute('aria-hidden','true');
 old.style.cssText='position:absolute;left:'+px(r.x)+';top:'+px(r.y)+';width:'+px(r.w)+';text-align:'+getComputedStyle(el.parentElement).textAlign+';font:'+getComputedStyle(el).font+';color:'+getComputedStyle(el).color+';z-index:5;pointer-events:none';
 $('stage').append(old);
 const leave=FX(old,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-9px)'}],250);
 leave.oncancel=leave.onfinish=()=>old.remove();
 FX(el,[{opacity:0,transform:'translateY(9px)'},{opacity:1,transform:'none'}],250);
}

/* ── список, шапка, карточка ── */
function renderList(quiet=false){
 const lists=tabRows(),list=lists[ui.tab],online=lists[1].length;
 const busy=lists[0].length&&lists[0].every(p=>p.orders==null)?'—':lists[0].reduce((n,p)=>n+(p.orders||0),0),pending=ui.loading==='pending',failed=ui.loading==='failed';
 const filtering=!!ui.modeFilter,digits=()=>all(op?'#summary b':'#tabs b'),was=quiet?digits().map(b=>b.textContent):[];
 $('filterBar').hidden=!filtering;
 if(filtering)$('filterBar').firstElementChild.textContent=ui.modeFilter==='requests'?'Запросы на выход':'В режиме тетриса';
 $('summary').hidden=!op||failed||filtering;
 put_($('summary'),numbers([[pending?'—':online,'в сети','lc-live'],[pending?'—':lists[0].length-online,'не в сети'],[pending?'—':busy,'в пути','lc-gold']],'lc-summary'));
 tabs.hidden=op||failed||filtering;
 all('button',tabs).forEach((el,i)=>{
  put_(el,['Команда','В сети','Устройства'][i]+' <b>'+(pending?'—':lists[i].length)+'</b>');
  el.setAttribute('aria-selected',ui.tab===i);
  el.disabled=pending;
 });
 const collection=new Map();
 for(const p of list){if(!collection.has(p.group))collection.set(p.group,[]);collection.get(p.group).push(p)}
 let html=[...collection.entries()].map(group).join('');
 if(!list.length)html='<div class="lc-empty">'+(ui.tab===1?'Сейчас никого нет в сети':ui.tab===2?'Устройства не добавлены':'Водителей нет')+'</div>';
 if(ui.tab===2&&list.length&&!list.some(p=>p.online))html='<div class="lc-empty lc-offline-label">Устройства не в сети</div>'+html;
 if(op&&!pending&&!online&&list.length&&!filtering)html='<div class="lc-empty lc-offline-label">Сейчас никого нет в сети</div>'+html;
 if(pending){
  const skeleton='<div class="lc-row"><i class="lc-dot lc-off"></i><span class="lc-line"><i class="lc-skeleton"></i><i class="lc-skeleton"></i></span></div>';
  html=shapes.read(o.role).map(n=>'<div class="lc-card"><div class="lc-head"><i class="lc-skeleton"></i></div>'+skeleton.repeat(n)+'</div>').join('');
 }
 const y=scroll.scrollTop,held=quiet&&shadow.activeElement?.dataset?.id;
 if(put_($('groups'),html)&&quiet){
  scroll.scrollTop=y;
  if(held!=null)scroll.querySelector('[data-id="'+held+'"]')?.focus({preventScroll:true});
 }
 if(quiet)digits().forEach((b,i)=>countTransition(b,was[i]));
 const error=scroll.querySelector('.lc-error');
 $('groups').hidden=failed;
 if(!failed)error?.remove();
 else if(!error)scroll.insertAdjacentHTML('beforeend','<div class="lc-error">'+icon('failure',58)+'<strong>Не удалось загрузить</strong><button class="lc-btn" id="retry">Повторить</button></div>');
 scroll.setAttribute('aria-busy',pending);
 scroll.setAttribute('aria-label',filtering?$('filterBar').textContent:pending?'Загрузка…':failed?'Не удалось загрузить':op?'Водители':['Команда','В сети','Устройства'][ui.tab]);
}
function renderHeader(){
 const p=selected(), counts=$('modeCounts');
 const caption=!p||ui.view!=='card'||p.ghost?'':p.device?'устройство':p.role||[(p.group&&p.group!=='—'?'<span class="lc-identity">'+esc(p.group)+'</span> ':'')+(p.district?'<span class="lc-district">'+esc(p.district)+'</span>':''),op&&p.operator?'оператор '+esc(p.operator):''].filter(Boolean).join(' · ');
 put_($('heading'),'<div class="lc-title">'+(p?who(p):'Локатор')+'</div>'+(caption?'<div class="lc-caption">'+caption+'</div>':''));
 counts.hidden=!byMode('hidden').length||['failed','pending'].includes(ui.loading);
 counts.classList.toggle('lc-mini',!!p);
 for(const b of all('button',counts)){
  const key=b.dataset.mode,n=byMode(key).length,req=key==='requests';
  const label=(req?'Запросы на выход':'В режиме тетриса')+' · '+n;
  b.hidden=!n;
  b.setAttribute('aria-pressed',ui.modeFilter===key);
  if(b.getAttribute('aria-label')===label)continue;
  const was=b.querySelector('b')?.textContent;
  b.setAttribute('aria-label',label);b.title=label;
  b.innerHTML=icon(req?'exit':'game',req?17:20)+(req?'<span>Запросы</span>':'')+'<b>'+n+'</b>';
  if(n&&was&&was!=='0'&&!counts.hidden)countTransition(b.querySelector('b'),was);
 }
}
function renderPerson(){
 const p=selected();
 if(p.ghost){
  put_($('personFacts'),'<div class="lc-card" aria-busy="true"><div class="lc-status"><i class="lc-dot lc-off"></i><div><i class="lc-skeleton"></i><i class="lc-skeleton"></i></div></div>'+numbers([['—','в пути'],['—','сдал'],['—','точка']])+'</div>');
  put_($('personTools'),'');paintMode();
  return;
 }
 const [word,,info]=status(p);
 const details=(driver(p)?[[p.orders,'в пути','lc-gold'],[p.done,'сдал']].filter(v=>v[0]!=null):[]).concat([[since(p.age),'точка']]);
 const symbol=key=>icon(key,18),shown=op&&ui.line===p.id;
 // Одна линия, без времени: смотреть можно, а отрезков из неё не сложить
 const spans=shown&&routeOf()?.items,times=spans?.length&&spans.every(v=>v.from)?'<button id="shiftTimes" class="lc-btn">'+symbol('history')+'Интервалы</button>':'';
 put_($('personFacts'),'<div class="lc-card"><div class="lc-status">'+dot(p)+'<div><div class="lc-state '+(p.online?'lc-live':'lc-dim')+'">'+word+'</div><div class="lc-sub">'+info+'</div></div></div>'+numbers(details)+'</div>');
 put_($('personTools'),p.x==null?'':'<div class="lc-two"><button class="lc-btn" id="routeBtn"'+(op?' aria-pressed="'+shown+'"':'')+'>'+symbol('path')+'Маршрут</button>'+times+'<button class="lc-btn" id="closer">'+symbol('zoom')+'Приблизить</button></div>');
 paintMode();
}

/* ── режим тетриса в карточке ── */
let modeControl=null,modeStamp='';
const sending=new Map(),refused=new Set(),receipts=new Map();
function modeRecord(p){
 const row=driver(p)&&selected()===p&&ui.view==='card'?modes.read(p.key):null;
 return row&&{...row,since:stamp(row.since),asked:stamp(row.asked)};
}
function paintMode(force=false){
 const area=$('modeActions'),held=area.contains(shadow.activeElement)&&shadow.activeElement;
 drawMode(area,force);
 if(held)hold(held,area.querySelector('[role=slider],button'));
}
function drawMode(area,force){
 const p=selected(),row=p&&modeRecord(p),note=p&&receipts.get(p.key);
 const mark=!row?'':[row.driverId,row.revision,row.periodId,row.requestId,note?.text,sending.get(p.key),refused.has(p.key)].join('|');
 if(row&&!force&&mark===modeStamp)return;
 modeControl?.destroy();modeControl=null;modeStamp=mark;
 if(!row){area.replaceChildren();return}
 if(note&&note.revision===row.revision&&!row.requestId){
  area.innerHTML='<div id="modeResult" role="status" class="'+(note.lifted?'lc-live':'lc-sub')+'">'+icon(note.lifted?'check':'game',20)+'</div>';
  $('modeResult').append(note.text);
  return;
 }
 modeControl=bindLocatorMode(area,{read:()=>modeRecord(p),submit:submitMode,haptic,reduce:ui.reduced,resize:()=>layout('resize'),
  pending:sending.get(p.key)||'',failed:refused.has(p.key)});
}
async function submitMode(intent,controls){
 const {driverId:key,action,requestId,periodId,revision}=intent,p=book.get(key);
 if(!p||sending.has(key)||!modes.allows(intent)){paintMode(true);return}
 sending.set(key,action);refused.delete(key);
 const sent=modeControl;
 let reply=null,conflict=false,certain=true;
 try{
  reply=await limit(requestId!=null?o.decide(requestId,action==='lift'):o.command(p.name,action==='enter',periodId||''));
 }catch(e){
  if(gone)return;
  if(denied(e)){sending.delete(key);return}
  if(e?.payload?.mode)reply=e.payload,conflict=true;
  else certain=e?.status>=400&&e.status<500;
 }
 if(gone)return;
 if(reply){
  takeModes([[key,reply.mode]]);
  if(reply.tetris)try{o.board(reply.tetris)}catch{}
 }else if(!certain){
  // Ответ потерялся: могли и принять. Сначала спрашиваем сервер, что стало, потом говорим.
  await load();
  if(gone)return;
 }
 sending.delete(key);
 const now=modes.read(key),mine=ui.id===p.id&&ui.view==='card';
 if(!now||now.revision===revision&&now.periodId===periodId&&now.requestId===requestId){
  refused.add(key);
  later(()=>refused.delete(key),12000);
  if(mine&&modeControl===sent&&sent){controls.reject();modeStamp=''}
  else if(mine){paintMode(true);layout('data')}
  return;
 }
 if(reply&&!conflict)haptic(action==='enter'?'warn':'done');
 if(ui.modeFilter&&!byMode(ui.modeFilter).length)resetMode(!selected());
 else rememberList();
 if(requestId!=null&&!now.requestId){
  const by=reply?.by,lifted=conflict&&reply.lifted!=null?!!reply.lifted:!now.periodId;
  const note={revision:now.revision,lifted:lifted&&!conflict,text:conflict?'Уже решено: '+(lifted?'режим снят':'оставлен в режиме')+(by?' · '+by:''):lifted?'Режим снят':'Оставлен в режиме'};
  receipts.set(key,note);
  later(function finish(){
   if(gone)return;
   if(drag||phone.querySelector('button:active')){later(finish,90);return}
   if(receipts.get(key)===note)receipts.delete(key);
   if(ui.id===p.id&&ui.view==='card'){rememberList();render('state');appear($('hiddenMode'),230)}
  },1600);
 }
 render('state');
 if(mine)appear($('heading').querySelector('.lc-tag')||$('modeResult')||$('hiddenMode'),230);
}

/* ── фильтр режима и районы ── */
function rememberList(){
 if(hasList()&&!$('listBody').hidden&&!restore)ui.positions[ui.tab]=scroll.scrollTop;
}
function resetMode(restoreView=true){
 const saved=beforeMode;
 beforeMode=null;ui.modeFilter='';
 if(!saved)return;
 if(restoreView)Object.assign(ui,saved);
 else{
  ui.tab=saved.tab;ui.positions=saved.positions;ui.district=saved.district;
  if(selected()&&ui.district!==selected().group)ui.district='';
  if(selected()&&!tabRows()[ui.tab]?.includes(selected()))ui.tab=selected().device?2:0;
 }
 if(ui.id!=null&&!selected()){ui.id=null;ui.view='list';ui.calendar=false}
}
function filterMode(key){
 const before=panelState(),held=shadow.activeElement,was=ui.modeFilter;
 rememberList();
 if(key===ui.modeFilter||!key)resetMode();
 else{
  const {tab,level,positions,district,view,id,day,calendar,segment,fraction,intervals,line,routeLoad,collapsed}=ui;
  if(!beforeMode)beforeMode={tab,level,positions,district,view,id,day,calendar,segment,fraction,intervals,line,routeLoad,collapsed};
  Object.assign(ui,{modeFilter:key,district:'',positions:[0,0,0],view:'list',id:null,level:Math.min(level,1),tab:0,calendar:false,segment:-1,fraction:null,line:null,intervals:false,routeLoad:'',collapsed:false,day:0});
 }
 render();morphPanel(before);haptic();
 appear($('groups'),150);
 hold(held,$(was==='requests'?'modeExits':'modeActive'));
}
$('clearMode').innerHTML=icon('close',17);
const districts=$('districts'),mapRail=$('mapRail');
function renderRail(){
 const route=ui.view==='route';
 rail.hidden=!route||!ui.wide||ui.calendar;
 districts.hidden=!ui.tablet||route||['pending','failed'].includes(ui.loading);
 mapRail.hidden=rail.hidden&&districts.hidden;
 mapRail.classList.toggle('lc-zones',!districts.hidden);
 if(districts.hidden)return;
 const keys=['',...new Set(visible().filter(driver).map(p=>p.group))];
 if(keys.length===1){mapRail.hidden=true;return}
 if(districts.dataset.keys!==keys.join()){
  districts.dataset.keys=keys.join();
  districts.innerHTML='<i></i>'+keys.map(k=>'<button data-district="'+esc(k)+'">'+(esc(k)||'Все')+'</button>').join('');
  districts.style.setProperty('--areas',keys.length);
 }
 for(const b of all('button',districts))b.setAttribute('aria-pressed',b.dataset.district===ui.district);
 districts.firstElementChild.style.transform='translateX('+(100*Math.max(0,keys.indexOf(ui.district)))+'%)';
}
districts.onclick=e=>{
 const b=e.target.closest('button');
 if(!b)return;
 const area=b.dataset.district;
 if(area===ui.district&&!ui.modeFilter){map.fit();return}
 const before=panelState();
 if(ui.modeFilter){ui.modeFilter='';beforeMode=null}
 tabletAnchor=null;
 ui.district=area;
 if(!pool().includes(selected())){ui.id=null;ui.view='list';ui.line=null;ui.collapsed=false}
 if(area&&(!tabRows()[ui.tab].length||ui.tab===2))ui.tab=0;
 ui.positions=[0,0,0];
 render();morphPanel(before);appear($('groups'),140);haptic();
};
function showIntervals(open){
 const before=panelState();
 ui.intervals=open;
 rt.update('intervals');layout('resize');morphPanel(before);haptic();
}

/* ── шторка ── */
// Одна управляющая координата. На планшете это высота левой панели.
const levels=()=>[ui.ceil,Math.round(ui.h*.52),ui.h-(op?134:118)-ui.floor];
let pos=0,restore=false,scrollFrame=0;
function measure(){
 const head=grip.offsetHeight;
 if(ui.tablet){
  const h=head+$('detail').offsetHeight+$('groups').offsetHeight+$('summary').offsetHeight+$('filterBar').offsetHeight+(tabs.hidden?0:58)+16+(selected()?12:0);
  return ui.loading==='failed'?238:Math.min(ui.h-ui.ceil-ui.floor,h);
 }
 if(ui.view==='list'||ui.view==='entry')return levels()[ui.level];
 if(ui.view==='route')return Math.max(ui.ceil,ui.h-head-$('routeBody').offsetHeight-(ui.floor-20));
 return Math.max(ui.ceil,ui.h-head-(ui.collapsed?0:$('personBody').offsetHeight)-ui.floor);
}
function edges(){
 scroll.classList.toggle('lc-above',scroll.scrollTop>1);
 scroll.classList.toggle('lc-below',scroll.scrollHeight-scroll.clientHeight-scroll.scrollTop>1);
}
on(scroll,'scroll',edges);
function put(n){
 pos=n;
 const k=ui.tablet?0:clamp((levels()[1]-n)/(levels()[1]-ui.ceil),0,1);
 const gap=8*(1-k),left=ui.tablet?16:gap,y=ui.tablet?ui.ceil:n;
 const a=ui.satellite?.82:ui.light?.54:.58;
 panel.style.cssText='left:'+px(left)+';top:'+px(y)+';width:'+px(ui.tablet?380:ui.w-2*gap)+';height:'+px(ui.tablet?n:ui.h-y-gap)+';border-radius:'+(ui.tablet?'28px':'36px 36px '+px(54*(1-k))+' '+px(54*(1-k)))+';--inside:'+px(ui.tablet?20:20-gap)+';--base:'+px(ui.tablet?16:ui.floor-gap)+';--pane-a:'+(a+(.92-a)*k);
 phone.style.setProperty('--current-y',px(y));
 washCanvas.style.transform='translate3d('+px(-left)+','+px(-y)+',0)';
 const shown=ui.tablet?1:clamp((y-ui.ceil-104)/72,0,1);
 for(const c of [$('back'),tools,$('signal')]){
  c.style.opacity=String(shown);
  c.style.visibility=shown?'':'hidden';
  c.style.pointerEvents=shown===1?'':'none';
  c.style.setProperty('--control-scale',.9+.1*shown);
 }
 if(hasList()){
  if(restore)scroll.scrollTop=ui.positions[ui.tab];
  if(!scrollFrame)scrollFrame=requestAnimationFrame(()=>{scrollFrame=0;edges()});
 }
 if(ui.fraction!=null)rt.reposition();
}
function freeze(){const v=runSheet?.stop().v||0;runSheet=null;return v}
function layout(mode='resize',instant=false,velocity,after){
 const v=velocity??freeze();
 if(velocity!=null)freeze();
 const to=measure();
 ui.top=ui.tablet?ui.ceil:to;
 const done=()=>{
  runSheet=null;
  if(restore&&hasList())scroll.scrollTop=ui.positions[ui.tab];
  restore=false;
  edges();
  if(ui.fraction!=null)rt.reposition();
  after?.();
 };
 if(instant||ui.reduced||Math.abs(pos-to)<.5){
  if(ui.reduced&&!instant&&Math.abs(pos-to)>2)appear($('paneContent'));
  put(to);done();
 }else{
  const quick=Math.abs(v)>300;
  runSheet=spring({from:pos,to,v,response:quick?.32:.35,damping:quick?.86:1,onUpdate:put,onRest:done});
 }
 if(mode)map.update(mode);
}
function updateBar(){
 $('fit').setAttribute('aria-label',ui.view==='route'?'Показать весь маршрут':ui.id!=null&&selected()?.x!=null?'Показать на карте':'Показать всех');
 $('signal').hidden=ui.loading!=='missed';
 $('padBack').hidden=!ui.tablet;
 $('back').hidden=ui.tablet;
 $('listBody').hidden=!hasList();
 phone.dataset.view=ui.view;
 phone.classList.toggle('lc-inspect',ui.tablet&&!!selected());
 $('personBody').hidden=ui.view!=='card';
 $('routeBody').hidden=ui.view!=='route';
 renderRail();
 if(ui.view!=='route'){pop.hidden=true;$('routeBody').replaceChildren();rail.replaceChildren()}
 $('personBody').inert=ui.view!=='card'||ui.collapsed;
 if(ui.view==='card')$('personBody').style.opacity=ui.collapsed?'0':'';
}
function render(mode='view',instant=false){
 modeControl?.destroy();modeControl=null;modeStamp='';
 cancelAnimationFrame(coast);
 ui.collapsed=ui.tablet?false:ui.view==='list'?ui.level===2:ui.collapsed;
 updateBar();
 renderHeader();
 if(hasList()){scroll.inert=ui.collapsed;renderList();setThumb(ui.tab,true);restore=true}
 if(ui.view==='card')renderPerson();
 if(ui.view==='route')rt.update(mode);
 layout(mode,instant);
}
function pointOf(node){
 if(!node||!node.offsetWidth)return null;
 const r=node.getBoundingClientRect(),base=phone.getBoundingClientRect();
 return {x:r.left-base.left,y:r.top-base.top,w:r.width,h:r.height};
}

/* ── переходы ── */
function origin(id){
 const box=ui.view==='list'?scroll.querySelector('[data-id="'+id+'"]'):$('heading');
 if(!box)return null;
 const dotNode=ui.view==='list'?box.querySelector('.lc-dot'):$('personBody').querySelector('.lc-dot');
 const name=box.querySelector('.lc-focus'),at=pointOf(name);
 if(!at)return null;
 if(ui.view==='list'){
  const r=pointOf(scroll);
  if(!r||at.y+at.h<r.y||at.y>r.y+r.h)return null;
 }
 return {node:name,at,dotNode,spot:pointOf(dotNode)};
}
function converge(start,id){
 if(!start||ui.reduced)return;
 const dest=origin(id);
 if(!dest)return;
 const dy=ui.tablet?0:ui.top-pos;
 for(const [el,from,to] of [[dest.node,start.at,dest.at],[dest.dotNode,start.spot,dest.spot]]){
  if(!el||!from||!to)continue;
  const ghost=el.cloneNode(true),font=getComputedStyle(el);
  ghost.classList.add('lc-ghost');
  ghost.style.cssText='font:'+font.font+';font-size:'+font.fontSize+';font-weight:'+font.fontWeight+';letter-spacing:'+font.letterSpacing+';line-height:'+font.lineHeight+';color:'+font.color+';left:'+px(to.x)+';top:'+px(to.y+dy)+';margin:0';
  $('stage').append(ghost);
  const fly=FX(ghost,[{transform:'translate('+px(from.x-to.x)+','+px(from.y-to.y-dy)+') scale('+from.h/to.h+')'},{transform:'none'}]);
  el.style.visibility='hidden';
  const finish=()=>{ghost.remove();el.style.visibility=''};
  fly.onfinish=fly.oncancel=finish;
 }
}
// На планшете раскрывается верх списка. Стекло остаётся непрерывным.
function panelState(){
 const geometry={height:$('detail').offsetHeight,rail:pointOf(mapRail)};
 for(const node of [$('detail'),mapRail])node.getAnimations().forEach(a=>a.cancel());
 return geometry;
}
function morphPanel(before){
 if(!ui.tablet)return;
 const detail=$('detail'),to=detail.offsetHeight;
 if(!ui.reduced&&Math.abs(before.height-to)>1){
  detail.getAnimations().forEach(a=>a.cancel());
  const expand=FX(detail,[{height:px(before.height)},{height:px(to)}],450);
  expand.onfinish=()=>{edges();rt.reposition()};
 }
 if(!mapRail.hidden&&before.rail&&!ui.reduced){
  const r=pointOf(mapRail);
  if(r.w!==before.rail.w)FX(mapRail,[{left:px(before.rail.x),width:px(before.rail.w),height:px(before.rail.h)},{left:px(r.x),width:px(r.w),height:px(r.h)}],450);
 }
}
// При открытии со строки исходная прокрутка хранится отдельно от списка под карточкой.
let tabletAnchor=null;
function followSelection(){
 const active=scroll.querySelector('[aria-current=true]');
 if(!active||!scroll.clientHeight)return;
 const row=pointOf(active),box=pointOf(scroll);
 if(row.y<box.y)scroll.scrollTop-=box.y-row.y+12;
 else if(row.y+row.h>box.y+box.h)scroll.scrollTop+=row.y+row.h-box.y-box.h+12;
}
function swap(f,id){
 const held=shadow.activeElement,from=ui.view;
 if(ui.menu)menu(false,true);
 for(const el of all('.lc-ghost'))el.getAnimations().forEach(a=>a.cancel());
 const first=ui.view==='list';
 const before=panelState();
 const start=id!=null&&(!ui.tablet||first)?origin(id):null;
 rememberList();
 if(first&&ui.tablet)tabletAnchor={tab:ui.tab,district:ui.district,filter:ui.modeFilter,y:scroll.scrollTop};
 if(!ui.tablet&&first&&start&&!ui.reduced){
  const copy=$('paneContent').cloneNode(true);
  all('[id]',copy).forEach(n=>n.removeAttribute('id'));
  copy.removeAttribute('id');copy.inert=true;
  copy.querySelector('[data-id="'+id+'"]')?.style.setProperty('visibility','hidden');
  panel.append(copy);copy.querySelector('.lc-scroll').scrollTop=scroll.scrollTop;
  FX(copy,[{opacity:1},{opacity:0}],120).onfinish=()=>copy.remove();
 }
 ui.intervals=ui.calendar=ui.collapsed=false;ui.segment=-1;ui.fraction=null;ui.day=0;ui.routeLoad='';itemMark=null;
 drop(toast);$('notice').hidden=true;
 f();
 if(ui.tablet&&ui.view==='list'){
  if(tabletAnchor?.tab===ui.tab&&tabletAnchor.district===ui.district&&tabletAnchor.filter===ui.modeFilter)ui.positions[ui.tab]=tabletAnchor.y;
  tabletAnchor=null;
 }
 render();
 if(ui.tablet){
  morphPanel(before);
  if(ui.view==='card'){
   if(!ui.reduced&&Math.abs(before.height-$('personBody').offsetHeight)>1){
    const opening=$('detail').getAnimations()[0];
    if(opening)opening.addEventListener('finish',()=>{if(ui.view==='card')followSelection()},{once:true});
    else followSelection();
   }else followSelection();
  }
 }
 if(id!=null)converge(start,id);
 if(!ui.tablet||ui.view!=='list')appear(ui.view==='list'?$('listBody'):ui.view==='route'?$('routeBody'):$('personBody'),ui.view==='list'?150:230);
 const row=scroll.querySelector('[data-id="'+(ui.view==='list'?id:held?.dataset.id)+'"]');
 hold(held,live(row)?row:from==='route'&&($('shiftTimes')||$('routeBtn')));
 haptic();
}
function openPerson(id){
 const p=visible().find(p=>p.id===id);
 if(!p||!ui.tablet&&ui.view==='route')return;
 if(ui.id===id){if(ui.tablet){direct=null;back()}return}
 direct=null;
 swap(()=>{if(ui.line!==id)ui.line=null;ui.id=id;ui.view='card'},id);
}
async function openRoute(){
 const p=selected();
 if(!p)return;
 if(!op){swap(()=>{ui.view='route';wantRoute()});return}
 if(ui.line===p.id){ui.line=null;rememberList();render('view');haptic();return}
 let rec=routeRec(p.id,0);
 if(rec?.state!=='ok'||Date.now()-rec.at>POLL){
  if($('routeBtn')?.getAttribute('aria-busy')==='true')return;
  $('routeBtn')?.setAttribute('aria-busy','true');
  rec=await fetchRoute(p.id,0);
  if(gone)return;
  $('routeBtn')?.removeAttribute('aria-busy');
  if(selected()!==p||ui.view!=='card')return;
 }
 if(rec?.state!=='ok'){notify('Не удалось загрузить маршрут');return}
 if(!rec.data?.items.length){notify('Маршрута за смену ещё нет');return}
 ui.line=p.id;
 rememberList();render('view');appear($('shiftTimes'));haptic();
}
function back(){
 if(gone||ui.view==='entry')return;
 if(ui.menu){menu(false);return}
 if(ui.calendar){calendarOpen(false);return}
 if(map.dismiss())return;
 if(ui.view==='route'){swap(()=>{ui.view='card'});return}
 if(ui.view==='card'){
  if(direct===ui.id){leave();return}
  swap(()=>{ui.view='list';ui.id=null},ui.id);return;
 }
 if(ui.modeFilter){filterMode('');return}
 if(ui.district){districts.querySelector('button')?.click();return}
 leave();
}
function setDay(n){
 if(op||n<0||n>365)return;
 ui.day=n;ui.calendar=false;ui.segment=-1;ui.fraction=null;ui.collapsed=false;itemMark=null;
 wantRoute();
 updateBar();rt.update('day');layout('day');haptic();
}
function calendarOpen(value){
 if(op)return;
 ui.calendar=value;ui.fraction=null;ui.collapsed=false;
 if(!value&&ui.routeLoad&&routeRec(ui.id,ui.day)?.state==='ok')ui.routeLoad='';
 updateBar();rt.update('calendar');layout('resize');
}
function retryRoute(){
 wantRoute();rt.update('day');layout('day');
}
function pick(idx){
 const items=routeOf()?.items;
 if(ui.view!=='route'||!items)return;
 ui.segment=idx;ui.fraction=null;itemMark=items[idx]?.at||null;rt.update('segment');map.update('segment');haptic();
}
function scrub(i,f){
 ui.segment=i;ui.fraction=f;itemMark=routeOf()?.items[i]?.at||null;rt.update('scrub');map.update('scrub');
}
function notify(text){
 const note=$('notice');
 drop(toast);note.hidden=false;note.textContent=text;appear(note);
 toast=later(()=>{note.hidden=true},2300);
}
$('back').onclick=$('padBack').onclick=back;
$('fit').onclick=()=>{if(ui.view==='route'&&ui.segment!==-1)pick(-1);else{map.fit();haptic()}};
$('layers').onclick=()=>menu(true);

// Список: независимая прокрутка разделов, захват пружины и инерционный бросок.
let thumbPos=0,suppressUntil=0;
function setThumb(index,instant=false){
 tabMotion?.stop();
 const update=x=>{thumbPos=x;$('thumb').style.transform='translate3d('+x*100+'%,0,0)'};
 if(instant||ui.reduced)update(index);
 else tabMotion=spring({from:thumbPos,to:index,onUpdate:update});
}
function choose(index){
 if(index<0||index>2||op||ui.modeFilter||ui.loading==='pending')return;
 if(index!==ui.tab){
  tabletAnchor=null;ui.positions[ui.tab]=scroll.scrollTop;ui.tab=index;
  if(ui.district&&index===2){ui.district='';renderRail();map.update('view')}
  renderList();restore=true;layout('state');appear($('groups'),120);haptic();
 }
 setThumb(index);
}
let swipe;
tabs.onpointerdown=e=>{
 if(e.button||ui.loading==='pending'||swipe)return;
 const r=pointOf(tabs);
 swipe={id:e.pointerId,x:e.clientX,origin:thumbPos,width:(r.w-8)/3,moved:false};
 tabs.setPointerCapture(e.pointerId);
};
tabs.onpointermove=e=>{
 if(!swipe||swipe.id!==e.pointerId)return;
 const d=e.clientX-swipe.x;
 if(Math.abs(d)>4)swipe.moved=true;
 if(swipe.moved)setThumb(clamp(swipe.origin+d/swipe.width,0,2),true);
};
tabs.onpointerup=tabs.onpointercancel=e=>{
 if(!swipe||swipe.id!==e.pointerId)return;
 const ix=swipe.moved?Math.round(thumbPos):clamp(Math.floor((e.clientX-tabs.getBoundingClientRect().left-4)/swipe.width),0,2);
 choose(e.type==='pointercancel'?ui.tab:ix);swipe=null;
};
tabs.onclick=e=>{if(!e.detail&&e.target.closest('button'))choose(all('button',tabs).indexOf(e.target.closest('button')))};
tabs.onkeydown=e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){choose(clamp(ui.tab+(e.key==='ArrowRight'?1:-1),0,2));tabs.children[ui.tab+1].focus()}};
function stopCoords(){
 if(ui.view==='list')return levels();
 const was=ui.collapsed;
 ui.collapsed=false;
 if(ui.view==='route')rt.update('resize');
 const open=measure();
 ui.collapsed=true;
 if(ui.view==='route')rt.update('resize');
 const closed=measure();
 ui.collapsed=was;
 if(ui.view==='route')rt.update('resize');
 return [open,closed];
}
function settle(index,v=0){
 if(ui.tablet||ui.calendar)return;
 const before=ui.view==='list'?ui.level:Number(ui.collapsed);
 if(ui.view==='list'){ui.level=index;ui.collapsed=index===2}
 else ui.collapsed=index===1;
 if(ui.view==='route')rt.update('resize');
 if(ui.view==='card'){$('personBody').style.opacity=ui.collapsed?'0':'';$('personBody').inert=ui.collapsed}
 if(ui.view==='list')scroll.inert=ui.collapsed;
 layout('resize',false,v,()=>{if(before!==index)haptic()});
}
function flick(v){
 cancelAnimationFrame(coast);
 if(ui.reduced||Math.abs(v)<40)return;
 let last=performance.now(),y=scroll.scrollTop;
 function tick(now){
  const dt=clamp(now-last,0,40);last=now;
  v*=Math.exp(-dt/240);y+=v*dt/1000;scroll.scrollTop=y;
  if(Math.abs(v)>8&&y>0&&y<scroll.scrollHeight-scroll.clientHeight)coast=requestAnimationFrame(tick);
 }
 coast=requestAnimationFrame(tick);
}
panel.onpointerdown=e=>{
 suppressUntil=0;
 if(e.button||drag||ui.menu||e.target.closest('#tabs,#routeBody,#hiddenMode,button:not(.lc-row)'))return;
 const gripHit=grip.contains(e.target);
 if(ui.tablet&&gripHit)return;
 if(!ui.tablet&&(ui.calendar||(!gripHit&&ui.view!=='list'&&ui.view!=='card')))return;
 const scrolling=scroll.contains(e.target);
 if(!scrolling&&!gripHit&&ui.tablet)return;
 cancelAnimationFrame(coast);
 const intercepted=!!runSheet;
 const v=ui.tablet?0:freeze();restore=false;
 const points=ui.tablet?[]:stopCoords();
 drag={id:e.pointerId,gripHit,scrolling,points,v,first:e.clientY,last:e.clientY,when:performance.now(),initial:pos,start:scrolling?scroll.scrollTop:0,active:false,intercepted};
 if(gripHit)grip.setPointerCapture(e.pointerId);
};
panel.onpointermove=e=>{
 const g=drag;
 if(!g||g.id!==e.pointerId)return;
 const dy=e.clientY-g.first;
 if(!g.active&&Math.abs(dy)<4)return;
 if(!g.active){g.active=true;panel.setPointerCapture(e.pointerId)}
 const now=performance.now(),time=Math.max(6,now-g.when);
 g.v=clamp(.24*g.v+.76*(e.clientY-g.last)*1000/time,-3800,3800);
 g.when=now;g.last=e.clientY;
 if(ui.tablet){scroll.scrollTop=g.start-dy;return}
 const lo=g.points[0],hi=g.points.at(-1),travel=g.initial+dy-g.start;
 if(g.scrolling&&travel<=lo){
  put(lo);scroll.scrollTop=lo-travel;return;
 }
 if(g.scrolling)scroll.scrollTop=0;
 const y=travel<lo?lo+rubber(travel-lo,ui.h/4):travel>hi?hi+rubber(travel-hi,ui.h/5):travel;
 put(clamp(y,ui.ceil,ui.h-49-ui.floor));
};
function letGo(e){
 const g=drag;
 if(!g||e.pointerId!==g.id)return;
 drag=null;
 const released=e.type==='pointerup',v=released&&performance.now()-g.when<90?g.v:0;
 if(g.active)suppressUntil=performance.now()+240;
 if(ui.tablet){if(g.active)flick(-v);return}
 if(!g.active){
  if(g.gripHit&&!g.intercepted&&released)settle(ui.view==='list'?(ui.level===1?0:1):Number(!ui.collapsed));
  else if(g.intercepted)layout('resize');
  return;
 }
 if(g.scrolling&&scroll.scrollTop>0){settle(0);flick(-v);return}
 const y=pos+project(v);
 const nearest=g.points.reduce((best,n,i)=>Math.abs(n-y)<Math.abs(g.points[best]-y)?i:best,0);
 settle(nearest,v);
}
on(window,'pointerup',letGo,{capture:true});
on(window,'pointercancel',letGo,{capture:true});
on(panel,'click',e=>{
 if(e.detail&&performance.now()<suppressUntil){e.stopPropagation();e.preventDefault();return}
 const b=e.target.closest('button');
 if(!b)return;
 if(b.dataset.id!=null)openPerson(Number(b.dataset.id));
 if(b.id==='closer'){map.zoom();haptic()}
 if(b.id==='routeBtn')openRoute();
 if(b.id==='shiftTimes')swap(()=>{ui.view='route';ui.intervals=true;wantRoute()});
 if(b.dataset.mode||b.id==='clearMode')filterMode(b.dataset.mode||'');
 if(b.id==='retry'){ui.loading='pending';render('state');load()}
},{capture:true});
let wheeled=0;
on(panel,'wheel',e=>{
 if(ui.tablet||ui.view!=='list'||Math.abs(e.deltaY)<1)return;
 if(e.deltaY>0&&ui.level>0||e.deltaY<0&&ui.level<2&&scroll.scrollTop<1){
  e.preventDefault();
  const t=performance.now();
  if(t-wheeled>340)settle(ui.level+Math.sign(-e.deltaY));
  wheeled=t;
 }
},{passive:false});
grip.onkeydown=e=>{
 if(ui.tablet||ui.calendar||e.target.closest('button'))return;
 if(e.key===' '||e.key==='Enter'||e.key==='ArrowDown'||e.key==='ArrowUp'){
  e.preventDefault();
  const n=ui.view==='list'?ui.level:Number(ui.collapsed);
  settle(clamp(e.key==='ArrowDown'?n+1:e.key==='ArrowUp'?n-1:n?0:1,0,ui.view==='list'?2:1));
 }
};

/* ── меню карты ── */
let toolProgress=0;
function menu(open,instant=false){
 ui.menu=open;
 const icons=$('toolIcons'),body=$('mapMenu'),held=shadow.activeElement;
 tools.classList.remove('lc-press');
 const v=toolMotion?.stop().v||0;toolMotion=null;
 all('button',body).forEach((b,i)=>{
  b.setAttribute('aria-pressed',ui.satellite===Boolean(i));
  b.innerHTML=(i?'Спутник':'Схема')+(ui.satellite===Boolean(i)?icon('check',19):'');
 });
 $('layers').setAttribute('aria-expanded',open);
 tools.classList.toggle('lc-expanded',open);
 body.hidden=icons.hidden=false;
 body.inert=!open;icons.inert=open;
 if(open?icons.contains(held):body.contains(held))focusOn(open?body.children[+ui.satellite]:$('layers'));
 function resize(t){
  toolProgress=t;tools.style.width=px(48+130*t);tools.style.height=px(97+7*t);
  tools.style.setProperty('--r',px(24+2*t));
  body.style.opacity=clamp((t-.52)/.48,0,1);
  icons.style.opacity=clamp(1-t*2,0,1);
  body.style.transform=ui.reduced?'none':'translateX('+px((1-t)*35)+')';
 }
 function finish(){body.hidden=!open;icons.hidden=open;toolMotion=null}
 if(instant||ui.reduced){resize(+open);finish();if(!instant)appear(tools)}
 else toolMotion=spring({from:toolProgress,to:+open,v,onUpdate:resize,onRest:finish});
 if(!instant)haptic();
}
$('mapMenu').onclick=e=>{
 const opt=e.target.closest('button');
 if(!opt)return;
 lastLayer=ui.satellite=Boolean(+opt.dataset.layer);
 phone.dataset.map=ui.satellite?'satellite':'scheme';
 put(pos);map.update('layer');menu(false);
};
on(phone,'pointerdown',e=>{
 if(ui.menu&&!tools.contains(e.target)){
  e.stopPropagation();e.preventDefault();menu(false);
  // Это же касание ничего под собой не нажимает. У старых движков в click нет номера пальца.
  const free=()=>phone.removeEventListener('click',block,true),lifted=new AbortController();
  const block=end=>{if(end.pointerId==null||end.pointerId===e.pointerId){end.stopImmediatePropagation();end.preventDefault();free()}};
  phone.addEventListener('click',block,true);
  for(const type of ['pointerup','pointercancel'])window.addEventListener(type,end=>{
   if(end.pointerId===e.pointerId){lifted.abort();if(type==='pointerup'&&!gone)later(free,480);else free()}
  },{capture:true,signal:lifted.signal});
 }
},{capture:true});
for(const el of [tools,$('back')]){
 const spot=e=>{const r=el.getBoundingClientRect();el.style.setProperty('--mx',px(e.clientX-r.left));el.style.setProperty('--my',px(e.clientY-r.top))};
 on(el,'pointerdown',e=>{if(el===tools&&ui.menu)return;spot(e);el.classList.add('lc-press')});
 on(el,'pointermove',e=>{if(el.classList.contains('lc-press'))spot(e)});
 for(const event of ['pointerup','pointercancel','blur'])on(window,event,()=>el.classList.remove('lc-press'));
}
let keys=false;
on(window,'pointerdown',()=>{keys=false},{capture:true});
// «Назад» с клавиш — шаг только здесь: страница под локатором своего шага не делает
function press(e){
 // Поверх может стоять чужой экран (звонок): его клавиши не наши
 const r=host.getBoundingClientRect(),over=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
 if(over&&over!==host)return;
 if(e.key==='Escape'){e.preventDefault();e.stopPropagation();back()}
 if(e.key!=='Tab')return;
 const list=stops(),at=shadow.activeElement,i=list.indexOf(at);
 if(!list.length||(i<0?at&&(at!==phone||!e.shiftKey):i!==(e.shiftKey?0:list.length-1)))return;
 e.preventDefault();focusOn(list.at(e.shiftKey?-1:0));
}
on(host,'keydown',press);
on(window,'keydown',e=>{keys=true;if(e.target===document.body)press(e)},{capture:true});

/* ── сервер ── */
const limit=promise=>new Promise((ok,no)=>{
 const t=later(()=>no(new Error('timeout')),12000);
 Promise.resolve(promise).then(v=>{drop(t);ok(v)},e=>{drop(t);no(e)});
});
let sent=0,taken=0,flying=0,pollTimer=0,rounds=0;
// Доступ отобрали: на экране не остаётся ничего из прежнего
function denied(e){
 if(e?.status!==401&&e?.status!==403||e?.payload?.error==='test_mode')return false;
 if(gone)return true;
 clearInterval(pollTimer);pollTimer=0;
 people=[];book.clear();routes.clear();receipts.clear();beforeMode=null;direct=null;
 Object.assign(ui,{loading:'failed',view:'list',id:null,line:null,modeFilter:'',district:'',hidden:new Set(),requests:new Set(),calendar:false,tab:0,level:1});
 render('state');
 return true;
}
async function load(){
 if(gone)return false;
 const n=++sent;
 let data;
 flying++;
 try{data=await limit(o.load())}
 catch(e){
  if(gone||n<taken)return false;
  if(denied(e))return false;
  if(ui.loading==='pending'||ui.loading==='failed'){
   if(ui.loading==='failed')return false;
   ui.loading='failed';
   if(selected()?.ghost){ui.view='list';ui.id=null;direct=null}
   render('state');appear(scroll);
  }else if(ui.loading!=='missed'){
   ui.loading='missed';$('signal').textContent='Нет связи · '+hm(lastOk);
   updateBar();appear($('signal'));map.update('data');
  }
  return false;
 }finally{flying--}
 if(gone||n<taken)return false;
 taken=n;
 if(!pollTimer)poll();
 const first=ui.loading==='pending'||ui.loading==='failed';
 ui.loading='';
 take(data);lastOk=clockNow();
 if(first)arrive();else refresh();
 return true;
}
function arrive(){
 const p=selected();
 if(p?.ghost){
  // Открывали карточку, а человека в ответе нет — показываем список
  if(ui.view==='card'){ui.view='list'}
  ui.id=null;direct=null;
 }
 if(ui.id!=null&&!selected()){ui.id=null;ui.view='list';direct=null}
 render('first');
 appear(ui.view==='card'?$('personBody'):$('groups'));
}
const hands=()=>!!(drag||swipe||rt.busy()||map.touched()||phone.querySelector('.lc-tracking'));
let waiting=0,patience=0;
function refresh(){
 drop(waiting);waiting=0;
 if(gone||ui.view==='entry')return;
 // Под пальцем экран не меняем
 if(hands()||phone.querySelector('button:active')&&patience++<20){waiting=later(refresh,150);return}
 patience=0;
 if(ui.modeFilter&&!byMode(ui.modeFilter).length)resetMode(!selected());
 if(ui.line!=null&&!people.some(p=>p.id===ui.line))ui.line=null;
 if(ui.id!=null&&!selected()){direct=null;swap(()=>{ui.view='list';ui.id=null});return}
 if(ui.district&&!pool().length)ui.district='';
 updateBar();renderHeader();
 if(hasList())renderList(true);
 if(ui.view==='card')renderPerson();
 if(ui.view==='route'&&!ui.calendar&&!routeOf())rt.update('data');
 layout('data');
}
function poll(){
 pollTimer=setInterval(()=>{
  if(gone||document.hidden||flying)return;
  load();
  // Линия на экране дополняется реже точек: день на сервере считается целиком
  const id=ui.view==='route'?ui.day?null:ui.id:ui.line;
  if(++rounds%2===0&&id!=null&&routeRec(id,0)?.state==='ok')
   fetchRoute(id,0).then(rec=>{if(rec?.changed&&(ui.view==='route'?ui.id===id&&!ui.day:ui.line===id))routeChanged()});
 },POLL);
}
on(document,'visibilitychange',()=>{if(!document.hidden&&pollTimer&&!flying)load()});

/* ── размер, тема, вход и выход ── */
const probe=document.createElement('i');
probe.style.cssText='position:absolute;visibility:hidden;pointer-events:none;width:0;height:0;padding-top:var(--safe-top,0px);padding-bottom:var(--safe-bottom,0px)';
shadow.append(probe);
function size(){
 const w=host.clientWidth,h=host.clientHeight,safe=getComputedStyle(probe);
 if(!w||!h)return false;
 const above=parseFloat(safe.paddingTop)||0,below=parseFloat(safe.paddingBottom)||0,tablet=w>=700&&h>=500,wide=tablet&&w>=1000&&w>h;
 const next={w,h,tablet,wide,ceil:tablet?above+16:Math.max(16,above+10),floor:Math.max(tablet?16:20,below)};
 if(Object.keys(next).every(k=>ui[k]===next[k]))return false;
 Object.assign(ui,next);return true;
}
function style(){
 phone.dataset.theme=ui.light?'light':'dark';
 phone.dataset.map=ui.satellite?'satellite':'scheme';
 phone.classList.toggle('lc-tablet',ui.tablet);
 phone.classList.toggle('lc-narrow',ui.tablet||ui.w<400);
 phone.classList.toggle('lc-reduced',ui.reduced);
 phone.style.setProperty('--ceiling',px(ui.ceil));
 phone.style.setProperty('--floor',px(ui.floor));
 grip.tabIndex=ui.tablet?-1:0;
}
function resized(){
 if(gone||ui.view==='entry'||!size())return;
 rememberList();freeze();cancelAnimationFrame(coast);drag=swipe=null;
 for(const el of [mapRail,$('detail')])el.getAnimations().forEach(a=>a.cancel());
 style();put(ui.tablet?ui.h-ui.ceil-ui.floor:levels()[ui.level]);render('resize',true);
}
const watcher=new ResizeObserver(resized);
on(calm,'change',()=>{
 ui.reduced=calm.matches;style();map.update('state');
 if(ui.view==='route')rt.update('resize');
 if(runSheet)layout();
});
function theme(){
 if(gone||ui.light===!!o.light())return;
 ui.light=!ui.light;style();put(pos);map.update('layer');
}
// Экран растёт из того, что нажали, и туда же складывается
const caller=()=>typeof o.from==='function'?o.from():o.from;
function cutout(){
 const from=caller(),r=from?.isConnected&&from.getBoundingClientRect(),base=host.getBoundingClientRect();
 if(!r||!r.width||r.bottom<base.top||r.top>base.bottom)return null;
 return 'inset('+[r.top-base.top,base.right-r.right,base.bottom-r.bottom,r.left-base.left].map(n=>px(Math.max(0,n))).join(' ')+' round 20px)';
}
let gate=null;
function cross(open){
 const cut=ui.reduced?null:cutout();
 const frames=cut?[{clipPath:cut,opacity:.35},{clipPath:'inset(0px round 0px)',opacity:1}]:[{opacity:0},{opacity:1}];
 return gate=$('stage').animate(open?frames:frames.reverse(),{duration:cut?520:200,easing:'cubic-bezier(.2,.8,.2,1)',fill:open?'none':'forwards'});
}
function leave(){
 if(gone||ui.view==='entry')return;
 if(ui.menu)menu(false,true);
 ui.view='entry';clearInterval(pollTimer);host.style.pointerEvents='none';
 haptic();map.update('state');
 cross(false).onfinish=()=>close();
}
function close(){
 if(gone)return;
 gone=true;gate?.cancel();
 clearInterval(pollTimer);timers.forEach(clearTimeout);timers.clear();
 cancelAnimationFrame(coast);cancelAnimationFrame(scrollFrame);
 for(const m of [runSheet,tabMotion,toolMotion])m?.stop();
 watcher.disconnect();life.abort();modeControl?.destroy();rt.destroy();map.destroy();modes.destroy();
 const inside=!!shadow.activeElement;
 people=[];book.clear();routes.clear();receipts.clear();host.remove();
 const from=caller();
 if(inside&&from?.isConnected){
  from.focus?.({preventScroll:true});
  // Закрыли пальцем: рамка фокуса на кнопке не нужна
  if(!keys&&document.activeElement===from){from.style.outline='none';from.addEventListener('blur',()=>{from.style.outline=''},{once:true})}
 }
 try{o.closed()}catch{}
}
if(o.who){
 // Из чек-листа — сразу карточка: имя известно, остальное доедет
 const p=personOf(':'+o.who);
 Object.assign(p,{name:o.who,ghost:true,online:false});
 people=[p];ui.id=direct=p.id;ui.view='card';
}
size();style();put(ui.tablet?ui.h-ui.ceil-ui.floor:levels()[1]);menu(false,true);render('reset',true);
cross(true);focusOn(phone);
if(!ui.reduced){
 FX(panel,[{transform:'translateY('+px(ui.tablet?0:ui.h-pos+20)+')'},{transform:'none'}],580);
 for(const e of [tools,$('back')])FX(e,[{opacity:0,transform:'scale(.8)'},{opacity:0,offset:.46},{opacity:1,transform:'none'}],420);
}
haptic('light');
watcher.observe(host);
document.fonts?.ready.then(()=>{if(!gone&&!drag&&ui.view!=='entry')layout('resize',true)});
load();
return {close,back,theme,refresh(){if(!gone&&!flying)load()}};
}
let current=null;
window.AmbarLocator={
 open(o){
  current?.close();
  if(!document.getElementById('ambarLocatorFonts')){
   const s=document.createElement('style');s.id='ambarLocatorFonts';s.textContent=LOCATOR_FONTS;document.head.append(s);
  }
  const mine=current=openLocator({...o,closed(){if(current===mine)current=null;o.closed?.()}});
  return mine;
 }
};
})();
