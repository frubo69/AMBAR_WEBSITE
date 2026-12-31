/* AMBAR · раздел «Контакты · Звонки · Чаты» для STAR, оператора и водителя.
   Собрано tools/build_team_ui.py из team_ui/pkg (пакет AMBAR-Team-Messenger, как прислан)
   и team_ui/adapter.js (связка с сервером и телефоном). Руками не править.
   Значки: Lucide (ISC) — лицензия в team_ui/pkg/LUCIDE-LICENSE. */
(function(){
"use strict";
const CSS="#amt{\n --ribbons:url(\"data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20width%3D%22520%22%20height%3D%22800%22%20viewBox%3D%220%200%20520%20800%22%20fill%3D%22none%22%20stroke%3D%22%23f8c17e%22%20stroke-width%3D%220.62%22%20stroke-opacity%3D%220.14%22%3E%3Cpath%20d%3D%22M%20560%20120%20C%20210%20280%20370%20580%20-30%20560%22/%3E%3Cpath%20d%3D%22M%20563%20125%20C%20221%20285%20360%20577%20-32%20566%22/%3E%3Cpath%20d%3D%22M%20566%20130%20C%20232%20290%20350%20574%20-34%20572%22/%3E%3Cpath%20d%3D%22M%20569%20135%20C%20243%20295%20340%20571%20-36%20578%22/%3E%3Cpath%20d%3D%22M%20572%20140%20C%20254%20300%20330%20568%20-38%20584%22/%3E%3Cpath%20d%3D%22M%20575%20145%20C%20265%20305%20320%20565%20-40%20590%22/%3E%3Cpath%20d%3D%22M%20578%20150%20C%20276%20310%20310%20562%20-42%20596%22/%3E%3Cpath%20d%3D%22M%20581%20155%20C%20287%20315%20300%20559%20-44%20602%22/%3E%3Cpath%20d%3D%22M%20584%20160%20C%20298%20320%20290%20556%20-46%20608%22/%3E%3Cpath%20d%3D%22M%20587%20165%20C%20309%20325%20280%20553%20-48%20614%22/%3E%3Cpath%20d%3D%22M%20590%20170%20C%20320%20330%20270%20550%20-50%20620%22/%3E%3Cpath%20d%3D%22M%20593%20175%20C%20331%20335%20260%20547%20-52%20626%22/%3E%3Cpath%20d%3D%22M%20596%20180%20C%20342%20340%20250%20544%20-54%20632%22/%3E%3Cpath%20d%3D%22M%20599%20185%20C%20353%20345%20240%20541%20-56%20638%22/%3E%3Cpath%20d%3D%22M%20602%20190%20C%20364%20350%20230%20538%20-58%20644%22/%3E%3Cpath%20d%3D%22M%20605%20195%20C%20375%20355%20220%20535%20-60%20650%22/%3E%3Cpath%20d%3D%22M%20608%20200%20C%20386%20360%20210%20532%20-62%20656%22/%3E%3Cpath%20d%3D%22M%20611%20205%20C%20397%20365%20200%20529%20-64%20662%22/%3E%3Cpath%20d%3D%22M%20614%20210%20C%20408%20370%20190%20526%20-66%20668%22/%3E%3Cpath%20d%3D%22M%20617%20215%20C%20419%20375%20180%20523%20-68%20674%22/%3E%3Cpath%20d%3D%22M%20620%20220%20C%20430%20380%20170%20520%20-70%20680%22/%3E%3Cpath%20d%3D%22M%20623%20225%20C%20441%20385%20160%20517%20-72%20686%22/%3E%3Cpath%20d%3D%22M%20626%20230%20C%20452%20390%20150%20514%20-74%20692%22/%3E%3Cpath%20d%3D%22M%20629%20235%20C%20463%20395%20140%20511%20-76%20698%22/%3E%3Cpath%20d%3D%22M%20632%20240%20C%20474%20400%20130%20508%20-78%20704%22/%3E%3Cpath%20d%3D%22M%20635%20245%20C%20485%20405%20120%20505%20-80%20710%22/%3E%3Cpath%20d%3D%22M%20638%20250%20C%20496%20410%20110%20502%20-82%20716%22/%3E%3Cpath%20d%3D%22M%20641%20255%20C%20507%20415%20100%20499%20-84%20722%22/%3E%3Cpath%20d%3D%22M%20644%20260%20C%20518%20420%2090%20496%20-86%20728%22/%3E%3Cpath%20d%3D%22M%20647%20265%20C%20529%20425%2080%20493%20-88%20734%22/%3E%3Cpath%20d%3D%22M%20650%20270%20C%20540%20430%2070%20490%20-90%20740%22/%3E%3Cpath%20d%3D%22M%20653%20275%20C%20551%20435%2060%20487%20-92%20746%22/%3E%3C/svg%3E\");\n --detail-edge:clamp(12px,3.8cqw,16px);\n --bg:#0b0b0e;--page:#0b0b10;--header:#1c1c1e;--surface:#1c1c20;--text:#fafafa;--muted:#a5a5ae;--line:#ffffff17;\n --blue:#609cff;--action:#5088ef;--red:#ff7378;--green:#50d49e;\n --title-size:18px;--title-weight:600;--label-weight:500;--panel-radius:29px;--menu-radius:25px;\n --halo:inset 0 1px 0 #ffffff46,inset .7px 0 1px #ffffff20,inset 0 -1px 0 #ffffff17,inset -.6px 0 1px #ffffff18,0 4px 14px #0001;\n --message-size:18px;--team-list:clamp(300px,38%,393px);--room-head:65px;\n font:400 15px/1.4 -apple-system,BlinkMacSystemFont,system-ui,sans-serif;letter-spacing:-.24px;color:var(--text);color-scheme:dark;isolation:isolate;\n background:var(--bg);height:100%;width:100%;min-width:0;display:block;position:relative;overflow:hidden;\n -webkit-font-smoothing:antialiased;container:amteam / size;-webkit-tap-highlight-color:transparent;text-size-adjust:100%;-webkit-text-size-adjust:100%\n}\n#amt *,#amt *::before,#amt *::after{box-sizing:border-box}\n#amt [hidden]{display:none!important}\n#amt :is(h1,h2,h3,h4,p){margin:0;color:inherit;line-height:1.26}\n#amt :is(button,input,textarea){font:inherit;color:inherit;letter-spacing:inherit;margin:0;padding:0;background:none;border:0;min-width:0;box-shadow:none}\n#amt button{appearance:none;display:flex;align-items:center;justify-content:center;text-align:inherit;gap:8px;touch-action:manipulation;user-select:none;-webkit-user-select:none;transition:opacity .15s,background-color .2s,transform .23s cubic-bezier(.15,.8,.25,1)}\n#amt button:active{transform:scale(.966);opacity:.78}\n#amt button:disabled{opacity:.42}\n/* Keep the whole row tappable. Only the copy glyph responds to the press. */\n#amt button:has(>.copyGlyph):active{transform:none;opacity:1}\n#amt .copyGlyph{\n display:grid;flex:none;place-items:center;\n transition:transform .23s cubic-bezier(.2,.85,.32,1.3)\n}\n#amt .copyGlyph svg{grid-area:1/1;transition:opacity .14s,transform .2s cubic-bezier(.2,.8,.3,1)}\n#amt .copyGlyph svg:last-child{color:var(--blue);opacity:0;stroke-width:2.45;stroke-dasharray:24;stroke-dashoffset:24;transition:opacity .12s,stroke-dashoffset 0s .12s}\n#amt .copyGlyph.copied svg:first-child{opacity:0}\n#amt .copyGlyph.copied svg:last-child{opacity:1;stroke-dashoffset:0;transition:opacity .1s .06s,stroke-dashoffset .23s .06s ease-out}\n#amt .copyStatus{position:absolute;top:0;left:0;width:1px;height:1px;pointer-events:none;overflow:hidden;clip-path:inset(50%);white-space:nowrap}\n@media(prefers-reduced-motion:no-preference){\n #amt button:active>.copyGlyph{transform:scale(.8);transition-duration:.09s}\n #amt .copyGlyph.copied svg:first-child{transform:scale(.62)}\n}\n#amt :is(input,textarea){font-size:16px;caret-color:var(--blue);line-height:22px}\n#amt :is(input,textarea)::placeholder{color:#a7a3b0;opacity:1}\n#amt :focus-visible{outline:2px solid var(--blue);outline-offset:-1px}\n#amt :is(.find,.write):focus-within{box-shadow:inset 0 0 0 1px #609cff4a}\n#amt :is(.find,.write) :focus-visible{outline:none}\n#amt svg{display:block;flex:none;vertical-align:middle}\n#amt span,#amt div{min-width:0}\n#amt .scroll{min-height:0;overflow:auto;overscroll-behavior:contain;scrollbar-width:none;overflow-anchor:none}\n#amt .scroll::-webkit-scrollbar{display:none}\n#amt .ell{display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;min-width:0}\n#amt .col{flex:1;display:flex;flex-direction:column;align-items:stretch;gap:2px}\n#amt .row{display:flex;align-items:center;justify-content:space-between;gap:7px;min-height:21px}\n#amt .ic{width:44px;height:44px;border-radius:50%;flex:none}\n/* One frosted material. Use a solid counterpart if filtering is unavailable.\n   Only the inner rim catches light. The centre has no painted highlights. */\n#amt{\n --glass-fill:#2b2b30;--glass-day:#f6f6f8;--glass-filter:none;\n --glass-rim:inset 0 1px 1px #ffffff38,inset 0 -.8px 1px #ffffff1c,inset 0 0 0 .6px #ffffff12;\n --glass-depth:var(--glass-rim),0 5px 19px #00000029,0 1px 4px #0001;\n --glass-veil:#07070b47\n}\n@supports ((-webkit-backdrop-filter:blur(1px)) or (backdrop-filter:blur(1px))){\n #amt{\n   --glass-fill:rgba(56,56,62,.64);--glass-day:rgba(255,255,255,.72);\n   --glass-filter:blur(21px) saturate(135%) brightness(.86)\n }\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt{--glass-fill:#303035;--glass-day:#fafafa;--glass-filter:none;--glass-veil:#06060b9c}\n}\n#amt :is(.glass,.gpGlass,.fdMenu,.fdSheet,.panel,.invTray,.themeTray,.roomUndo,.note,.profileHint,.teamPlaceholder,.shTabs,.callFilter,.folderScroll,.folderNew){\n background:var(--glass-fill);box-shadow:var(--glass-depth);\n -webkit-backdrop-filter:var(--glass-filter);backdrop-filter:var(--glass-filter)\n}\n\n/* Folder management and wallpaper preview share one material. An inset\n   tint on the frosted parent keeps nested glass from blurring text twice. */\n#amt :is(.fdSheet,.fePage,.themeTray){\n --inset-fill:rgba(255,255,255,.065);\n --inset-rim:inset 0 1px 1px #ffffff1f,inset 0 0 0 .65px #ffffff0f;\n --tool-fill:rgba(255,255,255,.105);\n --tool-rim:var(--glass-rim),inset 0 -2px 6px #ffffff08,0 2px 6px #0002;\n font-synthesis:none\n}\n#amt :is(.fdHead,.feBar,.themeTopbar) h2{\n font-size:17px;font-weight:var(--title-weight);line-height:1.24;letter-spacing:-.3px;text-align:center\n}\n#amt :is(.fdHead .fdTool,.feBar .feRound,.themeTopbar button){\n width:44px;height:44px;border-radius:50%;background:var(--tool-fill);box-shadow:var(--tool-rim);\n -webkit-backdrop-filter:none;backdrop-filter:none\n}\n#amt :is(.fdGroup,.feGroup,.fdContent .fdCode,.fdFind,.feFind .feField){\n background:var(--inset-fill);box-shadow:var(--inset-rim)\n}\n#amt :is(.fdHead .fdAccent,.feBar .feDone,.themeTray .themeApply,.fdContent .fdSend){\n color:white;background:var(--action);background:color-mix(in srgb,var(--action) 92%,transparent);\n box-shadow:var(--tool-rim)\n}\n#amt :is(.fdHead .fdTool,.feBar .feRound,.themeTopbar button,.themeTray .themeApply,.fdContent .fdSend):active{\n transform:scale(.955);opacity:1;box-shadow:var(--tool-rim),inset 0 0 0 50px #ffffff13\n}\n#amt.pointerInput :is(.fdLayer,.themeStage) button:focus-visible{outline:none}\n@media (prefers-reduced-motion:reduce){\n #amt :is(.fdHead .fdTool,.feBar .feRound,.themeTopbar button,.themeTray .themeApply,.fdContent .fdSend):active{transform:none}\n}\n#amt .gold{color:var(--blue)}\n#amt .danger{color:var(--red)!important}\n#amt .quiet{background:#ffffff0d}\n#amt .layout{display:flex;position:relative;width:100%;height:100%;overflow:hidden}\n#amt .inbox,#amt .room{position:relative;flex:1 1 0;min-width:0;min-height:0;display:flex;flex-direction:column;overflow:hidden;padding-top:var(--team-top,env(safe-area-inset-top,0px));padding-bottom:var(--team-bottom,env(safe-area-inset-bottom,0px))}\n#amt .inbox{background:radial-gradient(ellipse at 29% -17%,#32282e 0%,transparent 42%),#111016}\n#amt .ibhead{display:flex;align-items:center;justify-content:space-between;padding:18px 17px 15px 20px}\n#amt h1{font-size:30px;font-weight:770;letter-spacing:-1.45px}\n#amt .find,#amt .field{display:flex;gap:8px;align-items:center;border-radius:23px;background:#ffffff0d;height:42px;flex:none;margin:0 16px 9px;padding:0 14px;color:var(--muted);box-shadow:inset 0 0 0 1px #ffffff07}\n#amt .find input{flex:1;color:var(--text);background:transparent}\n#amt .rows{padding:3px 8px 18px;flex:1}\n#amt .chatRow{width:100%;text-align:left;gap:13px;position:relative;min-height:75px;padding:11px 12px 11px 10px;border-radius:21px}\n#amt .chatRow::after{content:'';position:absolute;bottom:0;left:71px;right:13px;height:1px;background:var(--line)}\n#amt .chatRow:last-child::after{display:none}\n#amt .chatRow strong,#amt .identity strong{font-weight:600;font-size:17px;line-height:21px;letter-spacing:-.32px}\n#amt .chatRow .prv{font-size:13.6px;color:#aca7b6}\n#amt .chatRow.hasUnread .prv{color:#efebf3}\n#amt .prv em{color:var(--blue);font-style:normal}\n#amt .count{display:grid;place-items:center;color:white;background:var(--action);height:20px;min-width:20px;padding:0 5px;border-radius:20px;font-size:11.5px;font-weight:770}\n#amt time{font-weight:520;font-size:11.5px;font-variant-numeric:tabular-nums;display:inline-flex;align-items:center;gap:4px;color:var(--muted);white-space:nowrap}\n#amt time svg,#amt .hasUnread time{color:var(--blue)}\n#amt .ava{width:var(--av);height:var(--av);display:grid;place-items:center;flex:none;border-radius:50%;font-weight:670;font-size:calc(var(--av)*.38);background-size:301% 301%;box-shadow:inset 0 0 0 1px #fff2}\n#amt .ava.ga{\n color:white;font-weight:550;letter-spacing:-.03em;line-height:1;\n background:linear-gradient(to bottom,var(--face-top),var(--face-end));\n box-shadow:inset 0 .7px 1.2px #ffffff38,inset 0 0 0 .5px #ffffff12\n}\n#amt .ava.ga.tone0{--face-top:#e69971;--face-end:#c9635c}\n#amt .ava.ga.tone1{--face-top:#7baffb;--face-end:#4f6adc}\n#amt .ava.ga.tone2{--face-top:#e48cba;--face-end:#b359a5}\n#amt .ava.ga.tone3{--face-top:#58c6b6;--face-end:#288885}\n#amt .ava.ga.tone4{--face-top:#ac98f7;--face-end:#7255c6}\n#amt .tone0{background:linear-gradient(148deg,#735a41,#3b2b26);color:#ffe0a6}\n#amt .tone1{background:linear-gradient(148deg,#476270,#222942);color:#cee1ff}\n#amt .tone2{background:linear-gradient(148deg,#765264,#3f263b);color:#ffcbe3}\n#amt .tone3{background:linear-gradient(148deg,#51796d,#1f3638);color:#bbf6dd}\n#amt .tone4{background:linear-gradient(148deg,#696091,#362a52);color:#e0d4ff}\n#amt .room{isolation:isolate;background:radial-gradient(ellipse at 83% 15%,#4b3830 0%,#30232a77 32%,transparent 68%),radial-gradient(ellipse at 0% 85%,#2d273b 0%,transparent 69%),#141419}\n#amt .paper{position:absolute;inset:0;z-index:-1;background:var(--ribbons) center/cover no-repeat;opacity:.63;pointer-events:none}\n/* Keep the title centered in the conversation, independent of the back badge. */\n#amt header{position:relative;z-index:2;display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:6px;padding:8px clamp(10px,3.8cqw,16px);min-height:var(--room-head);flex:none;container:chatHeader / inline-size}\n#amt header>.glass{height:44px;color:#fff;border-radius:24px}\n#amt .back{grid-column:1;justify-self:start;min-width:44px;gap:0}\n#amt .back:has(.backCount:not([hidden])){padding-inline:6px 10px}\n#amt .back svg{stroke-width:2.3}\n#amt .backCount{background:white;color:#101013;min-width:21px;padding-inline:5px;border-radius:12px;font-size:13px;font-weight:550;line-height:18px;text-align:center;letter-spacing:-.25px;font-variant-numeric:tabular-nums}\n#amt .identity{grid-column:2;justify-self:center;--side:50px;--available:calc(100cqi - 2 * var(--side));width:max-content;min-width:min(178px,var(--available));max-width:min(330px,var(--available));padding-inline:10px;text-align:center}\n#amt .back:has(.backCount:not([hidden]))+.identity{--side:var(--back-side,85px)}\n#amt .identity .col{gap:0;flex:0 1 auto}\n#amt .identity strong{line-height:20px}\n#amt .identity small{font-size:12px;font-weight:400;line-height:15px;letter-spacing:-.1px;color:#b1b1b7}\n#amt .chatAvatar{grid-column:3;justify-self:end;width:44px;overflow:hidden}\n#amt .chatAvatar .ava{font-size:17px;font-weight:600}\n@container chatHeader (max-width:348px){\n #amt header .back:has(.backCount:not([hidden])){padding-inline:3px 7px}\n #amt header .back svg{width:22px}\n #amt header .backCount{font-size:12px;padding-inline:4px}\n #amt .identity{--back-side:72px;padding-inline:6px}\n}\n@container chatHeader (max-width:305px){\n #amt header .backCount{display:none}\n #amt header .back:has(.backCount:not([hidden])){width:44px;padding:0}\n #amt .identity{--back-side:50px;padding-inline:4px}\n}\n#amt small{font-size:12px;color:#b9b4be;line-height:1.35}\n\n#amt .blank{display:flex;align-items:center;justify-content:center;flex-direction:column;text-align:center;gap:13px;min-height:120px;color:var(--muted);font-size:14px;min-width:0;padding:21px;margin:auto}\n#amt .blank svg{color:var(--blue)}\n#amt .feed{flex:1;display:flex;flex-direction:column;padding:8px 14px 14px;-webkit-mask-image:linear-gradient(transparent,black 10px,black calc(100% - 5px),transparent);mask-image:linear-gradient(transparent,black 10px,black calc(100% - 5px),transparent);-webkit-touch-callout:none;touch-action:pan-y}\n#amt .feed>*{flex:none}\n#amt .older,#amt .day{align-self:center;color:#d4d1de;font-size:13px;font-weight:600;margin:6px 0 12px}\n#amt .day:first-child{margin-top:auto;padding-top:8px}\n#amt .line{display:flex;position:relative;flex-direction:column;align-items:flex-start;margin-top:3px;max-width:100%}\n#amt .line.isGroup:not(.self){padding-left:34px}\n#amt .line.self{align-items:flex-end}\n#amt .line.start{margin-top:7px}\n#amt .miniav{position:absolute;left:0;bottom:1px}\n#amt .bub{position:relative;padding:7px 10px;display:flow-root;font-size:var(--message-size);font-weight:400;line-height:22px;letter-spacing:-.28px;max-width:min(85%,450px);min-width:62px;overflow-wrap:anywhere;white-space:normal;background:linear-gradient(115deg,#35323f,#302f39);box-shadow:inset 0 1px 0 #ffffff0c,0 2px 3px #0000000e;border-radius:18px;transition:transform .19s;user-select:none;-webkit-user-select:none}\n#amt .self .bub{background:linear-gradient(125deg,#74543a,#614331);color:#fff7ea}\n#amt .tail.self .bub{border-bottom-right-radius:7px}\n#amt .tail:not(.self) .bub{border-bottom-left-radius:7px}\n#amt .room .line.tail:after{content:'';position:absolute;bottom:0;left:-5px;width:13px;height:13px;pointer-events:none;background:var(--tBubble,#282634);clip-path:path('M5 0 C5 6 4 10 0 13 Q9 13 13 9 L13 0 Z')}\n#amt .room .line.tail.self:after{left:auto;right:-5px;scale:-1 1;background:var(--tEnd,#625de6)}\n#amt .room .line.tail.isGroup:not(.self):after,#amt .room.selecting .line.tail:not(.self):after{left:29px}\n#amt .author{display:block;line-height:1.15;color:var(--blue);font-size:14px;font-weight:600;margin-bottom:3px}\n#amt .bub time{float:right;gap:2px;margin:7px 0 -1px 6px;font-size:12px;font-weight:400;letter-spacing:-.1px;color:#c3becb;line-height:15px}\n#amt .bub time svg{width:16px;height:15px;stroke-width:2.2}\n#amt .self time{color:#efd3b2}\n#amt .bubbleActions{position:absolute;width:25px;height:24px;opacity:0;pointer-events:none;top:3px;left:calc(100% + 1px)}\n#amt .self .bubbleActions{left:auto;right:calc(100% + 1px)}\n#amt .bubbleActions:focus-visible,#amt .line:hover .bubbleActions{opacity:.7;pointer-events:auto}\n/* The avatar and the read receipt belong to different people. Keep them separate. */\n#amt .messageMeta{display:flex;align-items:flex-end;justify-content:space-between;gap:6px;margin-top:6px}\n#amt .bub .messageMeta time{margin:0;flex:none}\n#amt .reactions{display:flex;align-items:center;gap:4px;flex-wrap:wrap}\n#amt .react{height:30px;flex:none;gap:4px;padding:3px 9px;border-radius:20px;color:inherit;background:#ffffff1a;position:relative}\n#amt .react.mine{background:#ffffff35}\n#amt .react .reactionIcon{display:grid;place-items:center;width:22px;font-size:18px;line-height:22px;letter-spacing:0}\n#amt .react .ava{font-size:12px;box-shadow:none}\n#amt .react .ava+.ava{margin-left:-11px;box-shadow:0 0 0 1.5px #292736}\n#amt .self .react .ava+.ava{box-shadow:0 0 0 1.5px var(--tEnd,#615fec)}\n#amt .react b{font-size:14px;font-weight:550;padding-inline:1px}\n#amt .bub:has(.messageMeta){padding-bottom:4px}\n#amt .bub:has(.media) .messageMeta{margin:5px 4px 0}\n#amt .bub .forwarded{color:inherit;opacity:.8;font-weight:500;line-height:16px}\n#amt .bub.voice{width:276px;max-width:calc(100% - 12px);padding:11px 8px 8px 10px;border-radius:17px}\n#amt .bub.voice:has(.messageMeta){padding-bottom:4px}\n#amt .audioRow{display:flex;align-items:center;gap:9px;height:44px;padding-left:1px}\n#amt .audioRow .play{width:44px;height:44px;flex:none;position:relative;border-radius:50%;background:#fff;color:var(--tBubble,#2a2934)}\n#amt .self .play{color:var(--tStart,#6861ed)}\n#amt .play svg{fill:currentColor;stroke-width:1}\n#amt .rail{flex:1;min-width:0;position:relative;align-self:stretch;padding:6px 6px 0 0}\n#amt .rail input{position:absolute;inset:0;width:100%;opacity:0;height:100%}\n#amt .rail:focus-within{outline:1px solid currentColor;border-radius:8px}\n#amt .rail small{font-size:12px;line-height:15px;display:block;margin-top:3px;font-variant-numeric:tabular-nums;letter-spacing:0;color:var(--tMuted,#bdbacc)}\n#amt .peaks{height:16px;display:flex;align-items:flex-end;justify-content:space-around;gap:1px}\n#amt .peaks i{background:currentColor;opacity:.5;width:2px;min-width:0;border-radius:3px}\n#amt .peaks i.heard{opacity:1}\n#amt .audioRow .letters,#amt .audioRow .rate{flex:none;align-self:flex-start;position:relative;min-width:30px;height:30px;margin-top:-3px;border-radius:10px;font-size:13px;font-weight:550;letter-spacing:-.3px;color:inherit;background:#ffffff1f}\n#amt .audioRow .rate{width:35px;animation:teamDot .22s ease-out}\n#amt .audioRow :is(.letters,.rate):after{content:'';position:absolute;inset:-6px -4px}\n#amt .audioRow .letters.on{background:#ffffff30}\n#amt .transcript{margin:7px 2px 0 0;padding-top:7px;border-top:1px solid #ffffff30;color:inherit}\n#amt .asr{display:inline-block;margin-top:6px;font-size:12px;line-height:15px;color:inherit;opacity:.75}\n#amt .bub.voice>time{margin:4px 0 0 6px}\n#amt .bub.voice>.audioRow+time{position:relative;margin:-15px 0 0;z-index:1}\n#amt .self .bub.voice .rail small,#amt .self .bub.voice time{color:#ffffffbf}\n#amt .self .bub.voice time svg{color:#fff}\n#amt .bub.voice .messageMeta time{margin-right:-3px;margin-bottom:-1px}\n#amt .quote{display:flex;flex-direction:column;align-items:stretch;position:relative;gap:2px;margin:1px 0 7px;font-size:12px;background:#140e1829;border-radius:9px;padding:6px 9px 6px 11px;max-width:100%;width:100%;text-align:left}\n#amt .quote:before{content:'';width:3px;background:var(--blue);border-radius:8px;position:absolute;inset:4px auto 4px 2px}\n#amt .quote strong{font-weight:700;color:var(--blue)}\n#amt .quote .ell{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}\n#amt .media{border-radius:12px;width:208px;max-width:100%;height:156px;overflow:hidden;background:#100e18aa;position:relative}\n#amt .media img{display:block;width:100%;height:100%;object-fit:cover}\n#amt .file{max-width:100%;text-align:left;gap:9px;padding:5px 0;font-size:13px}\n#amt .bub:has(.media){padding:6px}\n#amt .bub:has(.media) time{margin:3px 4px 0}\n#amt .bub:has(.media) .words{display:block;padding:5px}\n#amt .toBottom{display:none;position:absolute;bottom:88px;right:16px;background-color:#393440c9;z-index:1}\n#amt .toBottom.show{display:flex}\n#amt footer{padding:5px 12px 14px;position:relative;background:linear-gradient(transparent,#100d1966);flex:none}\n#amt .compose{display:flex;align-items:flex-end;gap:8px}\n#amt .write{flex:1;border-radius:24px;padding:12px 17px;display:flex;min-height:46px;background-color:#635b6b33}\n#amt .recording :is(.plus,.write,.send){display:none}\n#amt .entry{font-size:var(--message-size);font-weight:400;letter-spacing:-.28px;width:100%;display:block;resize:none;scrollbar-width:none;max-height:116px;align-self:center}\n#amt .compose .ic{width:46px;height:46px}\n#amt .send{background:linear-gradient(140deg,#ffe6be,#eec285);color:#322212}\n#amt .send svg{stroke-width:2.5}\n#amt .sending .send{opacity:.6;animation:teamPulse 1s infinite alternate}\n#amt .mic{color:var(--blue)}\n#amt .plus svg{transition:transform .22s}\n#amt .plus.turned svg{transform:rotate(45deg)}\n#amt .ref{display:flex;align-items:center;gap:11px;font-size:13px;margin:0 3px 10px;padding-left:9px}\n#amt .ref>svg,#amt .ref strong{color:var(--blue)}\n#amt .attach{display:flex;gap:6px;padding:12px 0 0;animation:teamIn .22s ease-out}\n#amt .attach button{flex-direction:column;flex:1;gap:7px;font-size:12px;font-weight:600;background:#ffffff0c;border-radius:19px;padding:15px 0 13px}\n#amt .attach svg{color:var(--blue)}\n#amt .overlay{position:absolute;inset:0;z-index:5;display:flex;align-items:center;justify-content:center;background:var(--glass-veil);padding:14px}\n/* Put the veil on its own layer. An ancestor filter would cut the panel\n   off from the colours of the conversation behind it. */\n#amt .overlay:not(.invStage)::before{\n content:'';position:absolute;inset:0;pointer-events:none;z-index:-1;\n -webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)\n}\n#amt .panel{display:flex;flex-direction:column;max-height:100%;width:min(100%,410px);border-radius:var(--panel-radius);padding:14px 15px 17px;animation:teamIn .23s ease-out;overflow:hidden}\n#amt .small .panel{width:min(100%,365px)}\n#amt .panelTop{display:flex;align-items:center;justify-content:space-between;padding:0 0 13px 6px;gap:10px}\n#amt .panel h2{flex:1;font-size:var(--title-size);font-weight:var(--title-weight);letter-spacing:-.34px;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}\n#amt .panel .find,#amt .panel .field{margin:0 0 11px;height:44px}\n#amt .field{color:var(--text)}\n#amt .panel .field{padding-inline:16px;background:#10101468}\n#amt .person,#amt .groupBtn{width:100%;justify-content:flex-start;gap:12px;padding:8px 4px;text-align:left;min-height:46px}\n#amt .person strong{font-size:15.5px}\n#amt .person small{font-size:12px}\n#amt .groupBtn{font-weight:630;color:var(--blue);padding-left:11px;border-radius:13px;flex:none}\n#amt .groupBtn>svg:nth-child(2){margin-left:auto}\n#amt .panel :is(.person,.groupBtn):hover{background-color:#ffffff08}\n#amt .pickerFoot{padding-top:10px;display:grid;gap:6px}\n#amt .pickerFoot small{color:#dcd3c4;text-align:center;white-space:pre-wrap}\n#amt .pickerFoot small:empty{display:none}\n#amt .select{width:23px;height:23px;display:grid;place-items:center;border-radius:50%;box-shadow:inset 0 0 0 1.4px #ffffff37}\n#amt .chosen{color:white;background:var(--action)}\n#amt .primary,#amt .choices button{min-height:47px;font-size:16px;letter-spacing:-.24px;padding:0 11px;font-weight:var(--label-weight);border-radius:30px}\n#amt .primary{background:var(--action);color:white;box-shadow:inset 0 1px 1px #fff3}\n#amt .choices{display:flex;gap:8px;padding-top:14px}\n#amt .choices button{flex:1}\n#amt .member{display:flex;align-items:center}\n#amt .panel h4{font-size:13px;margin:16px 4px 5px;color:var(--muted)}\n#amt .panel p{font-size:14px;color:#bcb6c5;padding:0 5px}\n#amt .invite,#amt .hero{text-align:center;padding:4px 1px 14px}\n#amt .invite+.invite{padding-top:17px;border-top:1px solid var(--line)}\n#amt .panel h3{font-size:21px;letter-spacing:-.8px;margin:9px 0 4px;overflow-wrap:anywhere}\n#amt :is(.invite,.hero) .ava{margin:auto}\n#amt .preview{min-height:0;overflow:hidden}\n#amt .preview :is(img,video,audio){display:block;width:100%;max-height:60dvh;object-fit:contain;border-radius:17px}\n#amt .anchored{padding:0}\n#amt .context{position:absolute;width:min(274px,93%);max-height:calc(100% - 16px);overflow:auto;display:flex;align-items:flex-start;flex-direction:column;gap:6px;animation:teamIn .19s ease-out;transform-origin:top left}\n#amt .context.right{align-items:flex-end;transform-origin:top right}\n#amt .emoji,#amt .opt{border-radius:23px;padding:5px}\n#amt .emoji{display:flex;width:100%;flex:none}\n#amt .emoji button{font-size:23px;height:44px;flex:1;border-radius:50%}\n#amt .picked{background:#ffffff29}\n#amt .opt{width:196px;flex:none}\n#amt .opt button{justify-content:flex-start;padding:0 14px;gap:13px;width:100%;height:44px;border-radius:18px}\n#amt .opt button:hover{background:#ffffff12}\n#amt .note{position:absolute;z-index:9;left:50%;bottom:18%;transform:translateX(-50%);width:max-content;max-width:86%;font-size:14px;text-align:center;border-radius:20px;padding:10px 16px;}\n#amt .newMessage{animation:teamIn .24s cubic-bezier(.2,.8,.3,1)}\n#amt .blink .bub{animation:teamPulse .65s ease-in-out alternate 2}\n@keyframes teamPulse{to{box-shadow:inset 0 0 0 2px #efd2a9a8}}\n@keyframes teamIn{from{opacity:0;transform:translateY(7px) scale(.972)}to{opacity:1;transform:none}}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .inbox{flex:0 0 var(--team-list);border-right:1px solid var(--line)}\n #amt .back{display:none}\n #amt .active:after{display:none}\n #amt .feed{padding-inline:clamp(16px,3cqw,42px)}\n}\n@container amteam (width < 700px) or (aspect-ratio < 1/1){\n #amt .layout:not(.inside) .room,#amt .inside .inbox{display:none}\n #amt .inside:is(.revealing,.enteringRoom) .inbox{position:absolute;inset:0;display:flex;pointer-events:none}\n #amt .inside:is(.revealing,.enteringRoom) .room{box-shadow:-7px 0 25px #06050935}\n #amt .chatRow{min-height:78px}\n #amt .feed{padding-inline:10px}\n #amt .panel{max-height:100%;padding-bottom:14px}\n}\n@container amteam (max-width:354px){\n #amt footer{padding-inline:8px}\n #amt :is(.bub,.entry){font-size:17px}\n #amt .panel{padding:10px}\n}\n@media(prefers-reduced-motion:reduce){#amt *,#amt *::before,#amt *::after{transition:none!important;animation:none!important}}\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt .overlay:not(.invStage)::before{display:none}\n}\n\n\n#amt .ava[style*=\"background-image\"]{background-size:301% 301%;background-repeat:no-repeat}\n#amt .words,#amt .transcript{white-space:pre-wrap;overflow-wrap:anywhere}\n#amt .feed{padding-bottom:11px}\n#amt .glass{border:0}\n#amt .chatRow .prv{letter-spacing:-.14px}\n#amt .newMessage{transform-origin:10% 100%}\n#amt .newMessage.self{transform-origin:90% 100%}\n#amt button:focus-visible{outline-offset:-2px}\n#amt .person{border-radius:16px;padding-inline:7px}\n#amt .groupBtn{overflow-wrap:anywhere}\n#amt .bub.image,#amt .bub.video,#amt .bub.file{max-width:85%}\n#amt .people .person small{line-height:1.3}\n#amt .feed:has(.blank){justify-content:center}\n#amt .offline{color:inherit}\n#amt.offline .ibhead h1:after{content:'Нет связи';display:block;color:var(--red);font-size:11px;letter-spacing:0}\n@media (hover:none){#amt .bubbleActions:not(:focus-visible){display:none}}\n@media (hover:hover){#amt button{cursor:pointer}#amt button:disabled{cursor:default}}\n@media (max-height:490px){#amt .panel{padding-block:7px}#amt .panelTop{padding-bottom:4px}#amt .panel .find,#amt .panel .field{margin-bottom:4px;height:40px}#amt .panel .people{min-height:50px}#amt .panel .pickerFoot{padding-top:4px}#amt .overlay{padding:5px}#amt header{min-height:52px;padding-block:4px}#amt footer{padding-bottom:5px}#amt .ibhead{padding-block:6px}}\n\n/* Pointer, trackpad and touch motion inside the conversation. */\n#amt .feed{touch-action:pan-y pinch-zoom;overflow-x:hidden;overscroll-behavior-x:none}\n#amt .scroll,#amt .panelTop{-webkit-user-select:none;user-select:none}\n#amt .scroll :is(input,textarea){-webkit-user-select:text;user-select:text}\n#amt .panelTop{touch-action:none}\n#amt .bub img{-webkit-user-drag:none}\n#amt .bub,#amt .line.tail:after{transition:transform .32s cubic-bezier(.16,.96,.25,1.15)}\n#amt .tugging .bub,#amt .line.tail.tugging:after{transition:none;transform:translate3d(var(--shift,0px),0,0)}\n#amt .line.self.tail.tugging:after{transform:translate3d(calc(-1 * var(--shift,0px)),0,0)}\n#amt .pullCue{position:absolute;height:32px;width:32px;display:grid;place-items:center;pointer-events:none;border-radius:50%;background:#ffffff19;color:#fff4e0;box-shadow:var(--halo);transition:background .12s,color .12s}\n#amt .pullCue.ready{color:white;background:var(--action)}\n#amt .likePop::before{content:'❤️'}\n#amt .likePop{position:absolute;inset:auto 0 0;display:grid;place-content:center;font-size:23px;pointer-events:none;filter:drop-shadow(0 2px 6px #4c152f4a)}\n#amt .revealing{background-color:var(--bg)}\n#amt .revealing .room{pointer-events:none}\n#amt.grabbing,#amt.grabbing *{cursor:grabbing!important}\n#amt.grabbing .line .bubbleActions,#amt .line.tugging .bubbleActions{visibility:hidden}\n@media (hover:hover) {\n #amt .bub,#amt .panelTop h2{cursor:grab}\n}\n\n/* One persistent player. Only the visible pane reserves a slot for it.\n   Keeping it outside the feed preserves the decoder on navigation. */\n#amt{--pb-inset:var(--team-top,env(safe-area-inset-top,0px));--pb-height:40px;--pb-slot:calc(var(--pb-height) + 10px)}\n#amt .playBar{\n --pb-y:var(--pb-rest,var(--list-head));--pb-controls:#e1e1e6;--pb-secondary:#b8b8bf;\n position:absolute;z-index:4;left:16px;right:16px;top:calc(var(--pb-inset) + var(--pb-y));\n height:var(--pb-height);border-radius:24px;color:var(--text);isolation:isolate;\n animation:pbShow .25s cubic-bezier(.16,.76,.26,1);transition:top .22s cubic-bezier(.2,.8,.24,1)\n}\n#amt .playBar:where(:has(+.layout.inside[data-view=chats])){--pb-y:var(--room-head)}\n#amt .playBar:not([hidden])+.layout.inside .room>header{margin-bottom:var(--pb-slot)}\n#amt .playBar:where(:has(+.layout.inside .room[data-wallpaper$=\"-day\"])){\n color:#141624;--pb-controls:#343747;--pb-secondary:#5c6171;--pb-fill:var(--glass-day);\n --pb-shadow:0 1px 5px #25488622,inset 0 0 0 1px #152b4617\n}\n@container amteam (width < 700px) or (aspect-ratio < 1/1){\n #amt .playBar:not([hidden])+.layout :is(.ibhead,.hubHead){margin-bottom:var(--pb-slot)}\n}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .playBar{left:calc(var(--team-list) + 16px);--pb-rest:6px}\n}\n#amt .playBar:has(~:is(.profileScreen,.callProfile)),#amt .playBar:has(+.layout>.groupProfile){\n --pb-y:6px;--pb-controls:#e1e1e6;--pb-secondary:#b8b8bf;color:var(--text);\n --pb-fill:var(--glass-fill);--pb-shadow:var(--glass-depth)\n}\n#amt .playBar:not([hidden])~:is(.profileScreen,.callProfile),#amt .playBar:not([hidden])+.layout>.groupProfile{\n top:calc(var(--pb-inset) + var(--pb-slot));--team-top:0px\n}\n#amt .playBar:has(+.layout .room:is(.selecting,.tsActive)){visibility:hidden}\n#amt .pbRow{border-radius:inherit;background:var(--pb-fill,var(--glass-fill));box-shadow:var(--pb-shadow,var(--glass-depth));display:grid;grid-template-columns:74px minmax(0,1fr) 74px;align-items:center;height:100%}\n#amt .pbTransport,#amt .pbActions{display:flex;align-items:center;height:100%}\n#amt .pbActions{justify-self:end;padding-right:4px}\n#amt .pbRow button{height:100%;cursor:pointer;color:var(--pb-controls)}\n#amt .pbRow .pbToggle{width:40px;position:relative}\n#amt .pbRow .pbClose{width:37px}\n#amt .pbToggle svg{width:19px;height:19px;position:absolute;transition:opacity .15s,transform .24s cubic-bezier(.14,.7,.25,1.3)}\n#amt .pbToggle.on svg:first-child,#amt .pbToggle:not(.on) svg:last-child{opacity:0;transform:scale(.62)}\n#amt .pbPrev svg{transform:rotate(180deg)}\n#amt .pbRow :is(.pbPrev,.pbNext){width:24px}\n#amt .pbPrev svg,#amt .pbNext svg{width:15px}\n#amt .pbRow .pbInfo{min-width:0;color:inherit;gap:6px}\n#amt .pbCaption{min-width:0;display:grid;gap:1px;text-align:center;align-content:center;padding-bottom:2px}\n#amt .pbCaption :is(strong,span){display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:400;letter-spacing:0}\n#amt .pbCaption strong{font-size:12px;line-height:15px}\n#amt .pbCaption span{color:var(--pb-secondary);font-size:10px;line-height:12px}\n#amt .pbThumb{flex:none;width:28px;height:28px;border-radius:50%;overflow:hidden;background:#131315}\n#amt .pbThumb video{width:100%;height:100%;object-fit:cover;pointer-events:none}\n#amt .pbRow .pbRate{width:33px;color:var(--pb-secondary);-webkit-touch-callout:none}\n#amt .pbRate span{display:grid;place-items:center;position:relative;min-width:20px;height:20px;font-size:11px;font-weight:600;line-height:1;letter-spacing:-.3px;font-variant-numeric:tabular-nums}\n#amt .pbRate.fractional span{font-size:10px}\n#amt .pbRate span::before,#amt .pbRate span::after{\n content:\"\";position:absolute;left:0;right:0;height:1.35px;border-radius:1px;\n background:linear-gradient(to right,currentColor 12%,transparent 12% 21%,currentColor 21% 48%,transparent 48% 57%,currentColor 57%)\n}\n#amt .pbRate span::before{top:0}\n#amt .pbRate span::after{bottom:0}\n#amt .pbTrack{position:absolute;bottom:0;left:13px;right:13px;height:2px;pointer-events:none;border-radius:0 0 5px 5px;overflow:hidden}\n#amt .pbLine{width:100%;height:100%;background:var(--pb-controls);transform-origin:left center}\n#amt .playBar.playing:not(:has(.pbSeek:active)) .pbLine{transition:transform .23s linear}\n#amt .playBar .pbSeek{position:absolute;bottom:-4px;left:6px;width:calc(100% - 12px);height:11px;opacity:0;cursor:pointer;touch-action:none}\n#amt .playBar:has(.pbSeek:is(:active,:focus-visible)) .pbTrack{height:3px;background:#8884}\n#amt .pbOptions{\n position:absolute;right:0;top:calc(100% + 7px);width:min(224px,100%);color:var(--text);\n display:grid;gap:7px;transform-origin:calc(100% - 54px) top;animation:pbPop .19s cubic-bezier(.15,.83,.26,1)\n}\n#amt .pbOptions .glass{border-radius:22px;overflow:hidden;background:color-mix(in srgb,var(--glass-fill) 55%,#24242a)}\n#amt .pbOptions label{position:relative;display:flex;align-items:center;justify-content:center;height:44px}\n#amt .pbOptions output{font-size:15px;font-weight:550;font-variant-numeric:tabular-nums;position:relative;pointer-events:none}\n#amt .pbOptions label:before{content:'';position:absolute;inset:0 auto 0 0;width:var(--played);background:#ffffff35;border-right:1px solid #ffffff52}\n#amt .pbOptions input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:ew-resize;touch-action:none}\n#amt .pbOptions label:has(:focus-visible){outline:2px solid var(--blue);outline-offset:-2px}\n#amt .pbOptions div{padding:4px}\n#amt .pbOptions button{width:100%;height:42px;border-radius:18px;padding-inline:14px;font-size:15px;font-weight:400;justify-content:space-between}\n#amt .pbOptions button[aria-pressed=true]:after{content:'';width:6px;height:12px;border:solid currentColor;border-width:0 1.7px 1.7px 0;transform:translate(-5px,-1px) rotate(45deg)}\n#amt .pbOptions button:is(:hover,:active,:focus-visible){background:#ffffff15}\n@container amteam (max-height:405px){\n #amt .pbOptions button{height:clamp(29px,calc((100cqh - 193px)/4),40px)}\n}\n@keyframes pbPop{from{opacity:0;transform:translateY(-5px) scale(.92)}}\n#amt .playBar.waiting .pbToggle{animation:pbWait .8s alternate infinite}\n@keyframes pbWait{to{opacity:.5}}\n@keyframes pbShow{from{opacity:0;transform:translateY(-10px) scale(.98)}}\n@media (prefers-reduced-motion:reduce){#amt .playBar,#amt .pbOptions,#amt .playBar.waiting .pbToggle{animation:none}#amt .playBar.playing .pbLine{transition:none!important}}\n\n/* Tap switches the recording type in place. A hold arms the selected type. */\n#amt .compose:has(.recKey){position:relative}\n@media(prefers-reduced-motion:no-preference){\n  #amt .recKey.recArming>svg{transform:translateY(.6px) scale(.91);transition:transform .12s ease-out}\n  #amt .recKey>.recSwitch{animation:recSwitch .24s cubic-bezier(.18,.79,.27,1)}\n}\n@keyframes recSwitch{\n  0%{opacity:.2;transform:scale(.66)}\n  68%{opacity:1;transform:scale(1.06)}\n  100%{transform:none}\n}\n/* The recorder occupies the same row and button slots as the composer. */\n#amt .recHost{\n  --rec-ink:#fff;--rec-secondary:#c7c9d6;\n  --rec-action:#4288f3;\n  position:relative;display:flex;align-items:center;flex:1;min-width:0;height:46px;color:var(--rec-ink);\n  user-select:none;-webkit-user-select:none\n}\n#amt .recHost[hidden]{display:none}\n#amt .recStrip,#amt .recWait{\n  display:flex;align-items:center;gap:8px;flex:1;height:46px;min-width:0;padding:0 16px;\n  background:var(--rec-panel);box-shadow:var(--rec-edge);border-radius:24px\n}\n#amt .recWait{justify-content:center;color:var(--rec-secondary);font-size:14px}\n#amt .recHost button{width:46px;height:46px;flex:none;position:relative;border-radius:50%;color:inherit}\n#amt .recHost .recTrash{\n  margin-right:8px;background:var(--rec-control);box-shadow:var(--rec-edge);\n  transition:margin .21s ease,opacity .14s,transform .2s ease\n}\n#amt .recTrash:active{color:#ff6868}\n#amt .recDot{flex:none;width:8px;height:8px;background:#ff5959;border-radius:50%;animation:recPulse 1.15s ease-in-out infinite}\n#amt .recHost time{font-size:16px;line-height:20px;font-variant-numeric:tabular-nums;font-weight:450;letter-spacing:-.3px;color:inherit}\n#amt .recWave{display:flex;align-items:flex-end;justify-content:space-between;flex:1;min-width:0;gap:1px;height:20px;margin:0 0 0 4px;overflow:hidden;color:var(--rec-secondary)}\n#amt .recWave i{flex:0 1 2.4px;height:2px;min-width:0;border-radius:2px;background:currentColor;transition:height .095s linear}\n/* Same play, clock and mic anchors as pause. Only the editing rail unfolds. */\n#amt .recEditor .recStrip{padding-inline:6px 2px;gap:0;position:relative}\n#amt .recEditor .recStrip button{\n  display:grid;place-items:center;width:42px;height:44px;background:transparent;\n  margin:0;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none\n}\n#amt .recEditor .recStrip .recPlay{color:inherit;width:32px;margin-right:6px}\n#amt .recPlay svg{fill:currentColor;stroke-width:1}\n#amt .recEditor .recStrip .recResume{color:var(--rec-blue)}\n#amt .recEditor .recStrip .recTrash{margin-left:auto;color:var(--rec-red)}\n#amt .recEditor .recStrip .recTrash svg{width:21px;height:21px}\n#amt .recEditor .recStrip time,#amt .recEditor .recTotal{\n  font-size:15px;font-variant-numeric:tabular-nums;letter-spacing:-.3px;white-space:pre\n}\n#amt .recEditor .recTotal{color:var(--rec-secondary)}\n#amt .recHost .recWait progress{accent-color:var(--rec-blue);width:45%}\n#amt .recEditor .recRound{\n  bottom:calc(50cqh + 14px);width:min(352px,calc(100% - 22px),max(64px,100cqh - 213px))\n}\n#amt .recTrack{\n  position:absolute;bottom:54px;left:0;right:-54px;height:54px;\n  padding:10px 24px;border-radius:20px;touch-action:none;cursor:pointer;\n  background:var(--rec-panel);box-shadow:var(--rec-edge);\n  -webkit-backdrop-filter:var(--glass-filter);backdrop-filter:var(--glass-filter)\n}\n#amt .recTimeline{position:relative;height:100%;isolation:isolate;--rim:#ffcf54}\n#amt .recTimeline .recWave{\n  height:100%;margin:0;padding:3px 1px 5px;color:var(--rec-secondary);gap:1px\n}\n#amt .recTimeline .recWave i{flex-basis:2.6px;transition:none}\n#amt .recTimeline .recWave i.recPlayed{background:var(--rec-blue)}\n#amt .recTimeline canvas{border-radius:4px;position:absolute;inset:0;width:100%;height:100%;opacity:0}\n#amt .recTimeline canvas.ready{opacity:1;transition:opacity .15s}\n#amt .recTimeline [role=slider]:focus-visible{outline:2px solid var(--rec-blue);outline-offset:1px;border-radius:7px}\n#amt .recEditor .recStrip .recResume:disabled{opacity:.42}\n#amt .recTimeline .recWave i.recExcluded{opacity:.33}\n#amt .recVideo .recTimeline:before,#amt .recVideo .recTimeline:after{\n  content:\"\";position:absolute;inset-block:0;z-index:1;background:#0009;pointer-events:none\n}\n#amt .recTimeline:before{left:0;width:var(--from)}\n#amt .recTimeline:after{right:0;width:calc(100% - var(--to))}\n#amt .recRange{\n  position:absolute;left:var(--from);right:calc(100% - var(--to));inset-block:-1px;\n  border-block:2px solid var(--rim);pointer-events:none;z-index:2\n}\n#amt .recTimeline [role=slider]{position:absolute;top:-5px;height:44px;touch-action:none;z-index:4;cursor:ew-resize}\n#amt .recTimeline .recIn{right:calc(100% - var(--from));width:27px}\n#amt .recTimeline .recOut{left:var(--to);width:27px}\n#amt .recIn:before,#amt .recOut:before{\n  content:\"\";position:absolute;top:4px;bottom:4px;width:13px;\n  background:var(--rim);box-shadow:0 1px 2px #0001\n}\n#amt .recIn:before{right:-.5px;border-radius:8px 0 0 8px}\n#amt .recOut:before{left:-.5px;border-radius:0 8px 8px 0}\n#amt .recIn:after,#amt .recOut:after{\n  content:\"\";position:absolute;top:18px;width:6px;height:6px;transform:rotate(45deg);\n  border:solid #372b16;border-width:0 0 2px 2px;border-radius:1.5px\n}\n#amt .recIn:after{right:2px}\n#amt .recOut:after{left:2px;transform:rotate(225deg)}\n#amt .recTimeline .recCursor{\n  width:8px;left:var(--pos);transform:translateX(-50%);z-index:5;cursor:grab\n}\n#amt .recCursor:before{\n  content:\"\";position:absolute;left:2.5px;width:3px;top:1px;bottom:1px;border-radius:4px;\n  background:white;box-shadow:0 0 0 .6px #0002,0 1px 4px #0006\n}\n#amt .scrubbing .recCursor:before{transform:scaleX(1.25)}\n#amt .recEditor.recClear :is(.recResume,.recTotal,.recTimeline>*:not(.recWave),.recTimeline:before,.recTimeline:after){visibility:hidden}\n#amt .recEditor.recClear .recTrack{background:none;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none}\n@container(max-width:350px){\n  #amt .recEditor .recStrip button{width:37px}\n  #amt .recEditor .recStrip time,#amt .recEditor .recTotal{font-size:13px}\n}\n@media(prefers-reduced-motion:no-preference){\n  #amt .recTrack{animation:recTrackIn .22s cubic-bezier(.2,.8,.24,1)}\n}\n@keyframes recTrackIn{from{opacity:0;transform:translateY(7px) scale(.99)}}\n\n#amt .recKey{position:relative;touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}\n#amt .room .compose .recKey:is([data-rec=\"recording\"],[data-rec=\"preview\"]){\n  color:white;background:#4288f3;box-shadow:inset 0 1px 0 #ffffff35;opacity:1\n}\n#amt .recKey[data-rec=\"preview\"] svg{stroke-width:2.4}\n#amt .recKey[data-rec=\"recording\"] svg{display:none}\n#amt .stopShape{width:16px;height:16px;background:currentColor;border-radius:4px}\n\n#amt .recPress+.recKey[data-rec=\"recording\"] svg{display:block}\n#amt .recPress+.recKey .stopShape{display:none}\n#amt .recHold+.recKey::before{\n  content:'';position:absolute;inset:0;background:#478dff35;border-radius:50%;pointer-events:none;\n  transform:scale(calc(1.12 + .18 * var(--level,0)));transition:transform .14s ease-out\n}\n#amt .recRound{\n  position:absolute;z-index:1;bottom:calc(50cqh - 18px);left:calc(50% + 27px);\n  width:min(352px,calc(100% - 22px),max(84px,100cqh - 174px));aspect-ratio:1;\n  transform:translate(-50%,50%);border-radius:50%;overflow:hidden;isolation:isolate;\n  background:#16181e;box-shadow:0 3px 16px #0005,0 14px 52px #0007,inset 0 0 0 1px #ffffff35\n}\n#amt .room:has(.recVideo .recRound) .feed{\n  opacity:.42;pointer-events:none;filter:blur(3px)\n}\n#amt .room:has(.recVideo .recRound)>.paper{filter:blur(5px)}\n#amt .recVideo .recLock{z-index:2}\n@media(prefers-reduced-motion:no-preference){\n  #amt .recVideo.recHold .recRound{animation:recOpen .32s cubic-bezier(.17,.8,.2,1)}\n  #amt .room :is(.feed,.paper){transition:opacity .2s,filter .2s}\n}\n@keyframes recOpen{\n  from{transform:translate(-50%,60%) scale(.67);opacity:0}\n  to{transform:translate(-50%,50%) scale(1);opacity:1}\n}\n#amt .recRound video{\n  display:block;width:100%;height:100%;object-fit:cover;border-radius:50%;pointer-events:none\n}\n#amt .recRound video.selfie{transform:scaleX(-1)}\n#amt .recVideo:has(.recPlay) .recRound video{pointer-events:auto;cursor:pointer}\n#amt .recRound>svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}\n#amt .recRound>svg circle{\n  fill:none;stroke:#fff;stroke-width:1.25;stroke-dasharray:100;stroke-dashoffset:100;stroke-linecap:round;\n  filter:drop-shadow(0 0 1px #0006);transition:stroke-dashoffset .09s linear\n}\n#amt .recVideo.recClear .recRound{visibility:hidden}\n/* The recording row stays on the input baseline. The timer and hint have\n   independent anchors so the digits and a drag can't move the button. */\n#amt .recHost{\n  --rec-panel:var(--glass-fill);--rec-control:var(--glass-fill);--rec-edge:var(--glass-depth);\n  --rec-red:#ff646a;--rec-blue:#5ca6ff\n}\n#amt .room[data-wallpaper$=\"-day\"] .recHost{\n  --rec-panel:var(--glass-day);--rec-control:var(--glass-day);--rec-ink:#171922;--rec-secondary:#585c6a;\n  --rec-red:#e1303d;--rec-blue:#1676d6;--rec-edge:0 1px 6px #1727441a,inset 0 0 0 .7px #9099b030\n}\n#amt .recStrip,#amt .recWait,#amt .recLock,#amt .recHost .recTrash{\n  -webkit-backdrop-filter:var(--glass-filter);backdrop-filter:var(--glass-filter)\n}\n#amt .recSwipeHint,#amt .recLock,#amt .recTrash span,#amt .recHost :is(.recPause,.recReview){display:none}\n#amt .recHost:is(.recHold,.recLocked) .recStrip{\n  padding-inline:14px 4px;gap:6px;min-width:100%;isolation:isolate\n}\n#amt .recHost:is(.recHold,.recLocked) .recWave{\n  position:absolute;inset-inline:58px 28px;opacity:0;pointer-events:none\n}\n#amt .recHost:is(.recHold,.recLocked) time{\n  color:var(--rec-ink);font-size:16px;letter-spacing:-.25px;line-height:20px;font-weight:500;\n  font-variant-numeric:tabular-nums;white-space:nowrap;flex:none\n}\n#amt .recHost .recDot{background:var(--rec-red);width:9px;height:9px}\n#amt .recHold .recTrash{position:absolute;visibility:hidden;opacity:0;pointer-events:none}\n#amt .recHold .recSwipeHint{\n  display:flex;align-items:center;justify-content:center;gap:2px;pointer-events:none;\n  font-size:14px;letter-spacing:-.2px;font-weight:400;color:var(--rec-secondary);white-space:nowrap;\n  position:absolute;left:calc(50% + 25px);transform:translateX(calc(-50% - 27px * var(--pull,0)));\n  opacity:calc(1 - var(--pull,0) * .78);transition:color .15s\n}\n#amt .recSwipe time,#amt .recSwipe .recDot{opacity:calc(1.3 - var(--pull,0) * 1.5)}\n#amt .recSwipe .recSwipeHint{color:var(--rec-red)}\n#amt .recHold .recSwipeHint svg{flex:none;stroke-width:2.35}\n#amt .recHost.recLocked .recTrash{\n  position:absolute;left:calc(50% + 6px);translate:-50% 0;z-index:2;margin:0;width:auto;\n  height:44px;padding-inline:6px;background:none;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none;\n  font-size:16px;font-weight:500;letter-spacing:-.35px;color:var(--rec-red)\n}\n#amt .recLocked .recTrash>svg,#amt .recPaused :is(.recDot,.recFlip){display:none}\n#amt .recLocked .recTrash span{display:block}\n#amt .recLocked .recPause,#amt .recHost.recPaused .recReview{\n  width:42px;height:42px;margin-left:auto;color:var(--rec-red);display:grid;place-items:center\n}\n#amt .recLocked:not(.recPaused) .recPause svg{fill:currentColor;stroke-width:1}\n#amt .recHost.recPaused .recReview{width:32px;margin:0 -2px 0 -9px;color:var(--rec-ink)}\n#amt .recReview svg{fill:currentColor}\n#amt .recPaused .recPause{color:var(--rec-blue)}\n#amt .recLocked+.recKey[data-rec] svg{display:block;stroke-width:2.5}\n#amt .recLock{\n  position:absolute;bottom:calc(100% + 24px);right:-49px;width:40px;height:64px;\n  color:var(--rec-ink);background:var(--rec-control);box-shadow:var(--rec-edge);border-radius:22px;\n  flex-direction:column;align-items:center;justify-content:center;gap:6px;pointer-events:none;\n  transform-origin:center bottom\n}\n#amt .recLock svg:first-child{overflow:visible;flex:none}\n#amt .recLock .shackle{transform:rotate(-25deg);transform-origin:8px 12px;transition:transform .16s}\n#amt .recHold .recLock{\n  display:flex;height:calc(66px - 26px * var(--lift,0));bottom:calc(100% + 24px + 26px * var(--lift,0));\n  gap:calc(5px - 5px * var(--lift,0));opacity:calc(1 - var(--pull,0))\n}\n#amt .recHold .recLock svg:last-child{height:calc(16px - 16px * var(--lift,0));opacity:calc(.75 - .75 * var(--lift,0))}\n#amt .recLocked .recLock{display:flex;height:40px;bottom:calc(100% + 50px);opacity:0}\n#amt .recLocked .recLock .shackle{transform:none}\n#amt .recLocked .recLock svg:last-child{display:none}\n#amt .recHold+.recKey[data-rec=\"recording\"]{\n  transform:translate(calc(-54px * var(--pull-key,0)),calc(-27px * var(--rise,0))) scale(1.31);\n  transition:transform .11s ease-out;box-shadow:inset 0 1px 1px #ffffff40,0 3px 12px #162a4a36\n}\n#amt .recHold+.recKey::before{background:#4288f341;transform:scale(calc(1.14 + .26 * var(--level,0)))}\n#amt .recHold+.recKey svg{position:relative}\n@media(prefers-reduced-motion:no-preference){\n  #amt .recHold .recLock{animation:recLiftIn .24s cubic-bezier(.15,.8,.2,1)}\n  #amt .recHold .recSwipeHint svg{animation:recNudge 1.8s ease-in-out infinite}\n  #amt .recHold .recSwipeHint span{animation:recHintIn .26s ease-out}\n  #amt .recLocked .recLock{animation:recLocked .32s ease-out both}\n  #amt .recLocked :is(.recPause,.recTrash span),#amt .recLocked+.recKey>svg{animation:recSwitch .22s ease-out}\n}\n@keyframes recNudge{0%,65%,100%{transform:none}82%{transform:translateX(-4px)}}\n@keyframes recLiftIn{from{opacity:0;transform:translateY(15px) scale(.76)}}\n@keyframes recHintIn{from{opacity:0;transform:translateX(16px)}}\n@container amteam (max-width:365px){\n  #amt .recHold .recSwipeHint{font-size:13px;left:calc(50% + 30px)}\n  #amt .recHost:is(.recHold,.recLocked) .recStrip{padding-inline:10px 3px;gap:4px}\n  #amt .recHost:is(.recHold,.recLocked) time{font-size:15px}\n  #amt .recHold .recLock{right:-47px}\n  #amt .recHost.recLocked .recTrash{left:calc(50% + 10px)}\n}\n@container amteam (max-width:365px) or (max-height:470px){\n  #amt .recHold+.recKey[data-rec=\"recording\"]{\n    transform:translate(calc(-48px * var(--pull-key,0)),calc(-22px * var(--rise,0))) scale(1.16)\n  }\n  #amt .recHold+.recKey::before{transform:scale(calc(1.08 + .17 * var(--level,0)))}\n}\n/* Keep the waveform in its original slot throughout the Support bin animation. */\n#amt .recTrash svg{overflow:visible;transform-origin:50% 80%}\n#amt .recLid{transform-box:view-box;transform-origin:4.5px 6.5px;transition:transform .22s ease-out}\n@media(hover:hover) and (prefers-reduced-motion:no-preference){\n  #amt .recHost:not(.recClear) .recTrash:hover .recLid{transform:rotate(-19deg)}\n}\n#amt .recClear{pointer-events:none}\n#amt .recClear .recStrip{background:transparent;box-shadow:none;transition:background .16s,box-shadow .16s}\n#amt .recHost.recClear .recTrash{\n  color:#ffb3ad;background:transparent;box-shadow:none;transform:none;\n  transition:none;opacity:1;visibility:visible;z-index:2\n}\n#amt .room[data-wallpaper$=\"-day\"] .recClear .recTrash{color:#c63236}\n#amt .recClear .recLid{transition:none}\n#amt .recClear .recTrash::before{\n  content:\"\";position:absolute;inset:0;border-radius:inherit;background:#ff938a1f;\n  animation:recBinHalo 505ms ease-out both\n}\n#amt .recClear .recWave{position:relative;overflow:visible;z-index:3;pointer-events:none}\n#amt .recWave .recFold{\n  position:absolute;top:0;display:flex;align-items:flex-end;justify-content:space-between;\n  height:100%;pointer-events:none;transform-origin:center\n}\n#amt .recFold i{flex:none;transition:none}\n#amt .recClear :is(.recDot,time,.recPlay,.recLock,.recSwipeHint),#amt .recClear+.recKey{\n  animation:recRecede 135ms cubic-bezier(.2,.8,.24,1) forwards\n}\n#amt .recHold.recClear .recDot{visibility:hidden}\n@keyframes recRecede{to{opacity:0;transform:translateY(2px) scale(.75)}}\n@keyframes recBinHalo{\n  0%{transform:scale(.95);opacity:.6}\n  36%{transform:scale(1.03);opacity:1}\n  74%{transform:scale(.94);opacity:.85}\n  100%{transform:scale(1.18);opacity:0}\n}\n@keyframes recLocked{0%,55%{opacity:1;background:var(--rec-action);color:white;transform:translateY(-5px) scale(1.04)}100%{opacity:0;transform:translateY(1px) scale(.82)}}\n@keyframes recPulse{50%{opacity:.48}}\n#amt .room[data-wallpaper$=\"-day\"] .recHost{--rec-panel:#fff;--rec-control:#fff;--rec-ink:#192136;--rec-secondary:#606b83;--rec-edge:inset 0 0 0 .7px #25488622,0 1px 4px #25488614}\n@media(prefers-reduced-motion:reduce){\n  #amt .recHost,#amt .recHost *,#amt .recKey[data-rec],#amt .recKey[data-rec]::before{animation:none!important;transition:none!important}\n  #amt .recHold+.recKey::before{display:none}\n}\n\n/* Recording lens control. The camera feed, timer and audio keep their slots. */\n#amt .recRound .recFlip{\n  position:absolute;left:50%;bottom:clamp(6px,5%,18px);margin-left:-22px;\n  width:44px;height:44px;display:grid;place-items:center;color:#fff;touch-action:manipulation;\n  background:#1b1b207a;box-shadow:inset 0 1px 1px #ffffff5c,inset 0 0 0 .7px #ffffff40,0 2px 9px #0002;\n  -webkit-backdrop-filter:blur(18px) saturate(150%);backdrop-filter:blur(18px) saturate(150%)\n}\n#amt .recRound .recFlip svg{position:static;width:23px;height:23px}\n#amt .recRound .recFlip:disabled{opacity:.77}\n@media(prefers-reduced-motion:no-preference){\n  #amt .recRound .recFlip:disabled svg{animation:recFlipTurn .36s cubic-bezier(.22,.66,.34,1)}\n}\n@keyframes recFlipTurn{to{transform:rotate(180deg)}}\n\n#amt .recHost.recPaused .recRound .recFlip{display:none}\n\n/* Presence and activity share a single, stable line. */\n#amt .ava.online{position:relative;overflow:visible}\n#amt .ava.online::after{content:'';position:absolute;bottom:2%;right:2%;width:21%;height:21%;background:#76e3b2;border-radius:50%;box-shadow:0 0 0 2.4px #262129;animation:teamDot .26s ease-out}\n#amt .onlineText{color:#8edfc3}\n#amt .who{min-height:15px}\n#amt .live{display:flex;align-items:center;gap:6px;min-width:0;color:#81b4ff;font-weight:400}\n#amt .who .live{justify-content:center;gap:5px;color:#91baff}\n#amt .who .live>.ell{display:flex;align-items:center;gap:3px}\n#amt .liveAuthor{flex:0 1 auto}\n#amt .live i{display:flex;align-items:center;justify-content:center;gap:2px;height:15px;flex:none}\n#amt .live u{width:3.3px;height:3.3px;border-radius:4px;background:currentColor;animation:teamTyping 1.15s ease-in-out infinite}\n#amt .live.recLive i{gap:1.5px}\n#amt .live.recLive u{height:6px;width:1.7px;animation:teamSpeaking .94s ease-in-out infinite}\n#amt .recLive u:nth-child(even){height:10px}\n#amt .recLive u:nth-child(3){height:12px}\n#amt .recLive u:nth-child(4){animation-delay:-.71s}\n#amt .recLive u:nth-child(5){animation-delay:-.17s}\n#amt .live u:nth-child(2){animation-delay:-.86s}\n#amt .live u:nth-child(3){animation-delay:-.65s}\n#amt .recLive u:nth-child(2){animation-delay:-.51s}\n#amt .recLive u:nth-child(3){animation-delay:-.24s}\n@keyframes teamDot{from{transform:scale(.3);opacity:.2}}\n@keyframes teamTyping{0%,55%,100%{opacity:.55;transform:none}25%{opacity:1;transform:translateY(-2px)}}\n@keyframes teamSpeaking{0%,100%{transform:scaleY(.5)}26%{transform:scaleY(1)}54%{transform:scaleY(.36)}76%{transform:scaleY(.77)}}\n/* Lift a single message from the feed. Keep the visual copy inert. */\n#amt .feed .line.menuSource{visibility:hidden}\n#amt .context .emoji{max-width:352px}\n#amt .overlay.anchored{animation:teamDim .18s ease-out}\n@keyframes teamDim{from{opacity:0}}\n#amt .anchored .context{width:352px;max-height:calc(100% - 24px);gap:10px;overflow:visible;animation:none;align-items:flex-start}\n#amt .anchored .context.right{align-items:flex-end}\n#amt .context .emoji{padding:4px;display:grid;grid-template-columns:repeat(var(--cols,7),minmax(0,1fr));place-items:center;flex:none;border-radius:30px;position:relative;max-height:55%;transform-origin:20% 100%}\n#amt .context .emoji.expanded{border-radius:24px;flex:0 1 auto}\n#amt .emoji button{width:100%;height:44px;font-size:26px;line-height:1;text-align:center;border-radius:24px;position:relative}\n#amt .emoji button span{display:block;transition:transform .23s cubic-bezier(.15,.83,.31,1.35)}\n#amt .emoji .moreEmoji::before{content:'';position:absolute;inset:calc(50% - 15px);border-radius:50%;background:#ffffff21}\n#amt .emoji .moreEmoji svg{stroke-width:2.6;position:relative}\n#amt .emoji button.picked{background:#609cff20}\n#amt .context .emoji.expanded .moreEmoji{grid-column:var(--cols);grid-row:1}\n#amt .context .lifted{max-width:100%;min-height:34px;flex:0 1 auto;position:relative;overflow:hidden;border-radius:18px 18px 18px 6px}\n#amt .context .lifted.self{border-radius:18px 18px 6px 18px}\n#amt .context .lifted.roundLift{\n  flex:none;aspect-ratio:1;min-height:0;border-radius:50%;\n  box-shadow:0 3px 14px #0003;background:var(--glass-fill)\n}\n#amt .roundLift canvas{display:block;width:100%;height:100%;border-radius:50%}\n#amt .lifted.truncated{mask-image:linear-gradient(black calc(100% - 19px),transparent);-webkit-mask-image:linear-gradient(black calc(100% - 19px),transparent)}\n#amt .context .lifted .bub{max-width:100%;pointer-events:none;box-shadow:inset 0 1px #ffffff16}\n#amt .context .opt{width:min(222px,100%);padding:6px;flex:0 1 auto;min-height:48px;transform-origin:12% 0%;border-radius:var(--menu-radius);position:relative;overflow-x:hidden}\n#amt .context.right .opt,#amt .context.right .emoji{transform-origin:88% 0}\n#amt .opt button{font-size:15.5px;letter-spacing:-.3px;gap:14px;min-height:44px;position:relative;border-radius:18px;font-weight:var(--label-weight);transition:background .12s,transform .15s}\n#amt .opt button svg{stroke-width:1.75}\n#amt .opt button.danger{color:#ff807b!important}\n#amt .opt .pickAction{margin-top:7px}\n#amt .opt .pickAction::before{content:'';position:absolute;inset:-4px 14px auto;height:1px;background:#ffffff25}\n#amt .anchored .side{display:grid;grid-template-columns:minmax(0,1fr) 211px;grid-template-rows:auto minmax(0,1fr);align-content:start;place-items:start;gap:10px 16px}\n#amt .side .emoji{max-height:calc(100cqh - 118px);width:100%}\n#amt .side .lifted{grid-row:2;grid-column:1}\n#amt .side .opt{width:100%;grid-row:1/3;grid-column:2;max-height:calc(100cqh - 32px)}\n#amt .anchored .side.right{align-items:start}\n#amt .side.right .lifted,#amt .side.right:has(.roundLift) .emoji{justify-self:end}\n#amt .side:has(.expanded){grid-template-columns:1fr;max-width:350px}\n@media (hover:hover){\n #amt .context .emoji button:hover span{transform:translateY(-3px) scale(1.24)}\n #amt .opt button:hover{background:#ffffff17}\n #amt .targets .person:hover,#amt .pinBar button:hover{background:#ffffff0b}\n}\n/* Pin strip, forwarding destinations and batch actions. */\n#amt .pinBar,#amt .pinnedItem{display:flex;gap:6px;align-items:center}\n#amt .pinBar{margin:0 12px 4px;flex:none;border-radius:15px;background:#92baff10;box-shadow:inset 0 0 0 1px #80afff10;min-height:48px}\n#amt .pinBar button,#amt .pinnedItem button{border-radius:14px;min-height:44px}\n#amt .pinJump{flex:1;padding:5px 10px 6px;text-align:left;justify-content:flex-start;gap:9px}\n#amt .pinJump i{width:2.5px;height:30px;border-radius:1.5px;background:var(--blue);flex:none}\n#amt .pinJump .col{gap:0;font-size:13px;color:#ded9df}\n#amt .pinJump b{font-size:12px;color:var(--blue);letter-spacing:-.1px}\n#amt .pinList{min-width:44px;padding-inline:12px;color:var(--blue);font-size:13px}\n#amt .pinnedItem{padding:5px 0}\n#amt .pinnedItem+.pinnedItem{border-top:1px solid var(--line)}\n#amt .pinnedItem .pinJump strong{font-size:14px;color:var(--blue)}\n#amt .forwarded,#amt .sourceLine{display:flex;gap:5px;align-items:center;color:var(--blue);font-size:12px;font-weight:670;line-height:18px;padding-bottom:3px}\n#amt .sourceLine{margin:0 5px 10px;gap:8px;font-size:13px;color:#d9d4df}\n#amt .sourceLine svg{color:var(--blue)}\n#amt .targets .select{flex:none}\n#amt .targets .select svg{opacity:0;transform:scale(.45);transition:transform .2s,opacity .2s}\n#amt .targets .chosen svg{opacity:1;transform:scale(1)}\n#amt .pickerFoot .primary:disabled{opacity:.48}\n#amt .batch{display:flex;align-items:center;gap:5px;padding:4px 12px 12px;flex:none;animation:teamIn .27s ease-out}\n#amt .batch strong{flex:1;font-size:13px;text-align:center;font-weight:630;white-space:nowrap;font-variant-numeric:tabular-nums}\n#amt .forwardMany{border-radius:26px;background:var(--action);color:white;font-weight:var(--label-weight);font-size:14px;padding:0 14px;height:44px}\n#amt .selecting footer{display:none}\n#amt .selecting .line{padding-left:34px;transition:background-color .19s;isolation:isolate}\n#amt .selecting .miniav,#amt .selecting .bubbleActions{display:none}\n#amt .selecting .line .bub,#amt .selecting .reactions{pointer-events:none;cursor:default}\n#amt .selecting .line:not(.self) .bub{animation:teamChoose .24s cubic-bezier(.14,.83,.3,1)}\n#amt .selecting .line.isPicked:before{content:'';position:absolute;inset:-2px -50px;background:#609cff16;z-index:-1;animation:teamDim .18s linear}\n#amt .pickMark{height:44px;width:40px;position:absolute;left:-6px;bottom:0;animation:teamDot .23s ease}\n#amt .pickMark i{height:22px;width:22px;display:grid;place-items:center;border-radius:50%;box-shadow:inset 0 0 0 1.4px #ffffff68;transition:box-shadow .16s,background .17s}\n#amt .pickMark i svg{opacity:0;transform:scale(.4);stroke-width:2.8;transition:transform .25s cubic-bezier(.25,.91,.27,1.4),opacity .14s}\n#amt .isPicked .pickMark i{background:var(--blue);box-shadow:none}\n#amt .isPicked .pickMark i svg{opacity:1;color:#3b2b15;transform:scale(1)}\n#amt .dissolveLayer{position:absolute;overflow:hidden;pointer-events:none;z-index:2;contain:strict}\n#amt .dissolveLayer .dustSource,#amt .dissolveLayer .messageDust{position:absolute;pointer-events:none}\n#amt .dissolveLayer .bub{width:100%;max-width:none;transition:none}\n#amt .dissolveLayer .messageDust{z-index:1}\n@keyframes teamChoose{from{transform:translateX(-22px)}}\n@container amteam (max-width:357px){\n #amt .batch{gap:1px;padding-inline:5px}\n #amt .batch strong{font-size:12px}\n #amt .batch .forwardMany{padding-inline:10px;font-size:13px;gap:5px}\n #amt .batch .ic{width:42px}\n #amt .emoji button{font-size:23px}\n}\n@container amteam (max-height:470px){\n #amt .pinBar{margin-block:0;min-height:40px}\n #amt .sourceLine{display:none}\n #amt .context .opt button{height:42px;min-height:42px}\n #amt .panel .targets{min-height:40px}\n}\n#amt.pointerInput :is(.opt,.emoji,.panelTop) button:focus-visible{outline:none}\n#amt .note{pointer-events:none;overflow-wrap:anywhere;box-shadow:var(--halo),0 6px 18px #120e1c44;animation:teamInNote .27s cubic-bezier(.15,.83,.3,1)}\n@keyframes teamInNote{from{opacity:0;transform:translate(-50%,7px) scale(.93)}}\n#amt .context:not(.side) .lifted::before{content:none}\n#amt .context:not(.side) .emoji:not(.expanded){overflow:visible}\n#amt .context:not(.side) .emoji:not(.expanded)::before,#amt .context:not(.side) .emoji:not(.expanded)::after{content:'';position:absolute;bottom:-5px;left:36px;width:13px;height:7px;border-radius:0 0 8px 8px;background:var(--glass-fill);box-shadow:inset 0 -1px 0 #ffffff20;pointer-events:none}\n#amt .context:not(.side) .emoji:not(.expanded)::after{bottom:-10px;left:32px;width:5px;height:5px;border-radius:50%;background:var(--glass-fill)}\n#amt .context.right:not(.side) .emoji:not(.expanded)::before{left:auto;right:36px}\n#amt .context.right:not(.side) .emoji:not(.expanded)::after{left:auto;right:32px}\n#amt .pinBar .pinJump .col,#amt .context .opt button{font-variant-numeric:tabular-nums}\n#amt .ref:not([hidden]),#amt .batch:not([hidden]){animation:teamIn .23s cubic-bezier(.15,.83,.3,1)}\n#amt .feed .react{font-variant-numeric:tabular-nums}\n#amt .selecting .line.isPicked:before{inset-inline:-10px;border-radius:18px}\n\n/* Round video messages use the wallpaper directly, with two compact time labels. */\n#amt .line.tail:has(.roundNote)::after{display:none}\n#amt .line .bub.video:has(.roundNote){\n  padding:0;background:none;box-shadow:none;border-radius:0;max-width:min(90%,320px)\n}\n#amt .roundFrame{position:relative;width:fit-content;max-width:100%}\n/* Keyboard and screen readers retain a native slider. The pointer target is only the ring. */\n#amt .roundSeek{\n  display:none;position:absolute;inset:50% auto auto 50%;width:1px;height:1px;\n  opacity:0;pointer-events:none;clip-path:inset(50%)\n}\n#amt .roundNote.expanded+.roundSeek{display:block}\n#amt .roundDial{position:absolute;inset:0;width:100%;height:100%;overflow:visible;pointer-events:none;touch-action:none}\n#amt .roundDial circle{fill:none;stroke:transparent;stroke-width:34px;vector-effect:non-scaling-stroke;touch-action:none}\n#amt .roundNote.expanded~.roundDial circle{pointer-events:stroke;cursor:pointer}\n#amt .roundSeek:focus-visible+.roundDial{outline:2px solid var(--blue);outline-offset:3px;border-radius:50%}\n#amt .roundNote.expanded:active{transform:none;opacity:1}\n#amt .roundNote{\n  display:block;position:relative;isolation:isolate;width:min(62cqw,224px,48cqh);max-width:100%;\n  aspect-ratio:1;padding:0;border-radius:50%;background:#15171f;color:white;\n  box-shadow:0 2px 7px #0002;touch-action:pan-y;transition:width .26s cubic-bezier(.2,.75,.25,1)\n}\n#amt .roundNote.expanded{width:min(78cqw,300px,54cqh);scroll-margin-block:12px}\n#amt .roundNote>*{pointer-events:none}\n#amt .roundNote>video,#amt .roundNote>svg{\n  position:absolute;inset:0;display:block;width:100%;height:100%;border-radius:50%;object-fit:cover\n}\n#amt .roundNote>svg{box-shadow:inset 0 0 0 1px #ffffff25}\n#amt .roundNote>svg .roundProgress{\n  stroke-width:1.1;stroke-dasharray:100;stroke-dashoffset:100;stroke-linecap:round;\n  stroke:white;fill:none;filter:drop-shadow(0 0 1px #0008);transition:stroke-dashoffset .2s linear\n}\n#amt .roundNote:not(.expanded)>svg .roundProgress{opacity:0}\n#amt .roundNote .roundDot{fill:white;opacity:0;filter:drop-shadow(0 0 1px #0006)}\n#amt .roundNote.expanded:is(:not([data-sound]),.scrubbing) .roundDot{opacity:1}\n#amt .roundNote.expanded:not([data-sound])>svg,#amt .roundNote.scrubbing>svg{overflow:visible}\n#amt .roundNote:is(.scrubbing,:not([data-sound])) .roundProgress{transition:none}\n\n#amt .roundNote .roundTime,#amt .bub.video:has(.roundNote) time{\n  display:inline-flex;align-items:center;margin:0;gap:3px;padding:3px 7px;border-radius:15px;\n  background:#12172298;color:white;line-height:15px;font-size:12px;font-variant-numeric:tabular-nums;\n  -webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px)\n}\n#amt .roundTime{position:absolute;bottom:0;left:0}\n#amt .roundTime small{color:inherit;font:inherit}\n#amt .roundTime svg{opacity:.95}\n#amt .roundNote.expanded .roundTime svg{display:none}\n#amt .bub.video:has(.roundNote)>time{position:relative;margin-top:-21px;z-index:1;pointer-events:none}\n#amt .bub.video:has(.roundNote) .messageMeta{margin:4px 0 0}\n#amt .bub.video:has(.roundNote) :is(.author,.forwarded,.words,.quote){\n  width:fit-content;max-width:100%;padding:4px 10px;border-radius:14px;background:var(--tBubble,#282634);color:var(--tInk,#fff)\n}\n#amt .bub.video:has(.roundNote) .words{display:block;margin-top:6px;padding-right:80px}\n#amt .roundNote .roundResume{\n  position:absolute;inset:0 0 0 3px;margin:auto;width:20px;height:22px;opacity:0;\n  filter:drop-shadow(0 1px 3px #0009);transition:opacity .14s\n}\n#amt .roundNote.expanded:not([data-sound],.scrubbing) .roundResume{opacity:.94}\n@media(prefers-reduced-motion:reduce){\n  #amt .roundNote,#amt .roundNote>svg .roundProgress,#amt .roundNote .roundResume{transition:none}\n}\n\n/* Keep the entry baseline and the two outside controls fixed as the quote opens. */\n#amt .compose .write{flex-direction:column;justify-content:center;min-width:0;box-shadow:var(--halo);transition:background-color .2s}\n#amt .compose .write:focus-within{background-color:#6e64743b;box-shadow:var(--halo),inset 0 0 0 1px #ffdaa026}\n#amt .refSpace{overflow:hidden;flex:none;margin-inline:-5px -10px}\n#amt .write .ref:not([hidden]){display:grid;grid-template-columns:minmax(0,1fr);gap:5px;margin:0;padding:0 0 7px;animation:none}\n#amt .refLine{display:flex;align-items:center;gap:1px}\n#amt .refSource{display:flex;align-items:stretch;justify-content:center;flex-direction:column;flex:1;gap:1px;text-align:left;position:relative;padding-left:12px;min-height:44px;font-size:13px;letter-spacing:-.13px;line-height:1.35;color:#f5f2f6}\n#amt .refSource:before{content:'';position:absolute;inset:4px auto 4px 2px;width:3px;border-radius:4px;background:var(--blue)}\n#amt .refSource strong{font-weight:690}\n#amt .refAttachment .refSource:before{background:#e2dce697}\n#amt .refAttachment .refSource strong{color:#d8d1de}\n#amt .compose .refClose{width:44px;height:44px;color:#d4ced9;position:relative}\n#amt .refClose:before{content:'';position:absolute;inset:10px;border-radius:50%;background:#ffffff12}\n#amt .refClose svg{stroke-width:2}\n#amt .ref button:focus-visible{outline:2px solid var(--blue);outline-offset:-2px;border-radius:12px}\n#amt .compose .plus{position:relative}\n#amt .compose .plus svg{position:absolute;transition:opacity .15s,transform .28s cubic-bezier(.16,.85,.25,1)}\n#amt .plus svg:last-child{opacity:0;transform:rotate(-60deg) scale(.5)}\n#amt .plus.turned svg:first-child{opacity:0;transform:rotate(45deg) scale(.6)}\n#amt .plus.turned svg:last-child{opacity:1;transform:none}\n\n/* Each command lives on its own surface. The conversation remains visible between them. */\n#amt .selecting>header,#amt .selecting>.pinBar,#amt .selecting>.toBottom{display:none}\n#amt .batchHead,#amt .selecting>.batch{\n display:flex;align-items:center;justify-content:space-between;flex:none;gap:5px;align-self:center;\n position:relative;z-index:2;width:100%;padding:10px clamp(10px,3cqw,24px);pointer-events:none;animation:none\n}\n#amt .batchHead>* ,#amt .selecting>.batch>*{\n pointer-events:auto;background-color:#3a344271;box-shadow:var(--halo),0 4px 12px #0807101c;\n animation:amtPickIn .28s cubic-bezier(.16,.85,.25,1) backwards\n}\n#amt .batchHead>*{min-height:44px;white-space:nowrap;display:flex;align-items:center;justify-content:center;\n border-radius:99px;font-weight:595;letter-spacing:-.24px;font-size:14px;padding-inline:clamp(11px,3.8cqw,20px)}\n#amt .batchHead strong{font-variant-numeric:tabular-nums;font-weight:720;pointer-events:none;animation-delay:25ms}\n#amt .selecting>.batch{padding:9px clamp(15px,4cqw,31px) 13px}\n#amt .selecting>.batch .ic{width:49px;height:49px;--pickOffset:8px}\n#amt .selecting>.batch .ic:disabled{opacity:.42}\n#amt .selecting>.batch .ic:nth-child(2){animation-delay:22ms}\n#amt .selecting>.batch .ic:nth-child(3){animation-delay:44ms}\n#amt .selecting .line.isPicked:before{display:none}\n#amt .selecting .pickMark{height:min(44px,100%);top:0;bottom:0;margin-block:auto;left:-7px;touch-action:pan-y}\n#amt .selecting .pickMark i{height:23px;width:23px;box-shadow:inset 0 0 0 1.6px #ffffff9e}\n#amt .selecting .isPicked .pickMark i{background:#248cfc;box-shadow:inset 0 0 0 1.4px #fff}\n#amt .selecting .isPicked .pickMark i svg{color:#fff;stroke-width:3}\n@keyframes amtPickIn{from{transform:translateY(var(--pickOffset,-7px)) scale(.94);opacity:0}to{transform:none}}\n@container amteam (max-width:365px){\n #amt .batchHead{padding-inline:7px;gap:4px}\n #amt .batchHead>*{font-size:13px;padding-inline:9px}\n #amt .compose{gap:6px}\n #amt .compose .write{padding-inline:13px}\n #amt .compose .refClose{width:40px}\n #amt .refClose:before{inset:11px 9px}\n #amt .refSource{font-size:12px;padding-left:10px}\n}\n@container amteam (max-width:310px){\n #amt .batchHead>*{padding-inline:7px;font-size:12px}\n #amt .compose .ic:not(.refClose){width:44px;height:44px}\n}\n@container amteam (max-height:490px){\n #amt .batchHead,#amt .selecting>.batch{padding-block:5px}\n #amt .compose .entry{max-height:min(66px,18cqh)}\n}\n@media(prefers-reduced-motion:reduce){\n #amt .batchHead>*,#amt .selecting>.batch>*,#amt .compose .plus svg{animation:none;transition:none}\n}\n\n/* One navigation surface for the three sections. */\n#amt{--nav-bottom:max(10px,var(--team-bottom,env(safe-area-inset-bottom,0px)));--hub-pad:16px;--list-head:64px}\n#amt .layout{background:var(--page)}\n#amt .layout:not([data-view=chats])>:is(.inbox,.room){display:none}\n/* Section headers share a baseline, a search field and a control row. */\n#amt .layout{\n --list-secondary:#96969c;--list-rule:#fff4;--list-name:17px;--list-weight:620;--list-time:14.5px;\n --list-control:42px;--list-space:10px\n}\n#amt .layout[data-view=chats] .inbox,#amt .hubPane:has(>.hubHead){\n --page:#000;background:var(--header);--hub-pad:16px\n}\n#amt .hubPane:has(>.hubHead){container:directory / inline-size}\n#amt .hubPane{display:flex;flex-direction:column;position:relative;flex:1;align-items:stretch;padding-top:var(--team-top,env(safe-area-inset-top,0px));min-height:0}\n#amt .hubPane>*{width:100%;margin-inline:auto;max-width:680px}\n#amt .hubDetail,#amt .roomBase{display:none}\n/* The journal and directory keep their neutral detail pane. */\n#amt .layout.withList .hubDetail,#amt .layout:not(.inside) .room:not(.themeVacant){\n padding-block:0;\n background:radial-gradient(ellipse at 90% 0%,#7861ae10,transparent 70%),#0b0b10\n}\n#amt .teamPlaceholder{\n display:flex;align-items:center;justify-content:center;gap:8px;flex:none;\n margin:auto;width:fit-content;max-width:calc(100% - 32px);padding:10px 18px;border-radius:999px;\n font-size:15px;line-height:20px;font-weight:500;letter-spacing:-.24px;color:#ffffffda;\n pointer-events:none;user-select:none\n}\n#amt .teamPlaceholder svg{opacity:.62}\n/* Use the default chat artwork only while waiting for a conversation.\n   Nothing from the last conversation or a private photo is carried over. */\n#amt .roomBase,#amt .layout:not(.inside) .room[data-wallpaper=default]:has(>.teamPlaceholder:only-child){\n background:radial-gradient(ellipse at 12% 100%,#10152a,transparent 71%),\n            radial-gradient(ellipse at 95% 0%,#191426,transparent 70%),#08090e\n}\n#amt .roomBase::before,#amt .room[data-wallpaper=default]:has(>.teamPlaceholder:only-child)::before{\n content:'';position:absolute;inset:0;pointer-events:none;z-index:-1;\n background:radial-gradient(ellipse closest-side,#939bbe08,#929fdf26 115%,#a5a4dd2b 175%);\n -webkit-mask:var(--motif) center/308px 308px repeat;mask:var(--motif) center/308px 308px repeat\n}\n#amt :is(.room,.roomBase)>.teamPlaceholder{\n gap:9px;padding:11px 19px;font-weight:450;letter-spacing:-.15px;color:#f2f3f9;\n --glass-depth:inset 0 1px 1px #ffffff2b,inset 0 0 0 .7px #ffffff15,0 3px 14px #0002\n}\n#amt :is(.room,.roomBase)>.teamPlaceholder svg{color:#c4d5fb;opacity:.81}\n@media (prefers-contrast:more){\n #amt .roomBase::before,#amt .room[data-wallpaper=default]:has(>.teamPlaceholder:only-child)::before{display:none}\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt :is(.hubDetail,.room)>.teamPlaceholder{color:#fff;background:#2c2c2e;-webkit-backdrop-filter:none;backdrop-filter:none}\n #amt :is(.hubDetail,.room)>.teamPlaceholder svg{opacity:1}\n}\n\n#amt .hubPane>.callMount{position:absolute;inset:0;max-width:none;height:100%}\n#amt .layout .ibhead,#amt .hubHead{\n display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:6px;\n min-height:var(--list-head);padding:10px var(--hub-pad)\n}\n#amt :is(.ibhead,.hubHead) h1{\n display:flex;align-items:center;justify-content:center;gap:8px;white-space:nowrap;\n font-size:var(--title-size);font-weight:var(--title-weight);letter-spacing:-.34px;text-align:center\n}\n#amt .hubHead .ic:first-child{justify-self:start}\n#amt :is(.hubHead .listAction,.ibhead .newChat){\n justify-self:end;width:44px;height:44px;color:white;background:var(--action);box-shadow:inset 0 1px 1px #ffffff45\n}\n#amt.pointerInput :is(.hubTab,.accountDock,.hubHead .ic,.ibhead .ic,.hubPerson,.hubQuick):focus-visible{outline:none}\n#amt .editRooms{border-radius:24px;padding:0 14px;min-height:43px;justify-self:start;font-size:14px;font-weight:620;letter-spacing:-.2px}\n#amt .editRooms[aria-pressed=true]{color:var(--blue)}\n#amt :is(.inbox,.hubPane)>.find{\n background:#323235;border-radius:22px;height:var(--list-control);margin-bottom:var(--list-space);\n justify-content:center;color:#919196;box-shadow:none\n}\n#amt .inbox>.find{margin-inline:var(--hub-pad)}\n#amt .hubPane>.hubFind{width:calc(100% - var(--hub-pad) * 2);max-width:calc(680px - var(--hub-pad) * 2)}\n#amt :is(.inbox,.hubPane)>.find:focus-within{box-shadow:inset 0 0 0 1px #6aa9ff70}\n#amt :is(.inbox,.hubPane)>.find input{\n width:100%;flex:none;max-width:calc(100% - 26px);font-size:17px;font-weight:400;\n letter-spacing:-.3px;transition:width .26s cubic-bezier(.15,.83,.31,1)\n}\n#amt :is(.inbox,.hubPane)>.find input::placeholder{color:#99999d}\n/* Empty search fields can reserve space for an invisible native clear button. */\n#amt :is(.inbox,.hubPane)>.find input:placeholder-shown::-webkit-search-cancel-button,\n#amt :is(.inbox,.hubPane)>.find input:placeholder-shown::-webkit-search-decoration{display:none}\n#amt :is(.inbox,.hubPane)>.find:not(:focus-within) input:placeholder-shown{width:3.125em}\n#amt .layout .rows,#amt .hubScroll{padding:0 0 calc(82px + var(--nav-bottom));flex:1;scroll-padding-bottom:calc(82px + var(--nav-bottom));overscroll-behavior:contain}\n#amt .hubScroll{\n --person-face:52px;--person-gap:12px;--person-height:72px;--person-note:15px;\n padding-inline:var(--hub-pad);background:var(--page);overflow-x:hidden\n}\n/* Keep the upper rim visible during a long press at the start of the scroll area. */\n#amt .hubPane:has(.hubScroll>:is(.contactTop,.callTop):not([hidden]))>.hubFind{margin-bottom:calc(var(--list-space) - 4px)}\n#amt :is(.callTop,.contactTop){\n margin-inline:calc(-1 * var(--hub-pad));padding:4px var(--hub-pad) var(--list-space);background:var(--header)\n}\n/* Decorative surfaces follow the measured controls without resizing the\n   actual scroll track, shifting the dock or scaling labels. */\n#amt :is(.callTop,.contactTools,.chatKinds){position:relative}\n#amt :is(.railSkin,.railTail){\n position:absolute;pointer-events:none;border-radius:999px;display:grid;place-items:center;overflow:clip\n}\n#amt .railTail{color:#eee}\n#amt .railSkin>i{\n position:absolute;top:3px;bottom:3px;border-radius:inherit;background:#0b0c11a8;\n box-shadow:inset 0 .85px 1px #ffffff19,inset 0 -.65px 1px #ffffff11,0 1px 3px #0002\n}\n#amt .railSkin+:is(.callFilter,.contactFilter,.folderScroll){\n background:none;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none\n}\n#amt .railSkin+:is(.callFilter,.contactFilter,.folderScroll) .tabLens{opacity:0}\n#amt .railSkin+:is(.callFilter,.contactFilter,.folderScroll) .tabItems>button:not(:first-child){\n animation:amtRailLabels .19s ease-out .065s backwards\n}\n@keyframes amtRailLabels{from{opacity:0}}\n#amt .layout .inbox{padding-bottom:0}\n#amt .chatRow{padding:9px var(--hub-pad);border-radius:0;min-height:79px;gap:12px;--face:56px;touch-action:pan-y;transition:background .22s}\n#amt .chatRow:active,#amt .hubLine .hubPerson:active{background:#ffffff0b;transform:none;opacity:1}\n#amt .chatRow:after{left:calc(var(--face) + var(--hub-pad) + 12px);right:0;background:#ffffff1a;transform:scaleY(.7)}\n#amt .chatRow>.ava{--av:var(--face)!important}\n#amt .chatRow .ava.online:after,#amt .hubPane .ava.online:after{box-shadow:0 0 0 2px var(--page);background:#50d49e}\n#amt .chatRow .col{gap:2px}\n#amt .chatRow strong{font-size:16.5px;font-weight:730;letter-spacing:-.34px}\n#amt .chatRow time{font-size:12.5px;margin-left:auto;color:#9999a4;letter-spacing:0}\n#amt .chatRow.hasUnread time{color:#acaeb9}\n#amt .chatRow time svg{color:#76a9ff}\n#amt .chatRow .prv,#amt .chatRow.hasUnread .prv{color:#a5a4af;font-size:14.5px;line-height:19px;font-weight:510;white-space:normal;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow-wrap:anywhere;letter-spacing:-.15px}\n#amt .prv .previewAuthor{display:block;color:#edeaf1;white-space:nowrap;text-overflow:ellipsis;overflow:hidden}\n#amt .chatRow .prv .live{color:var(--blue)}\n#amt .chatRow .count{color:#fff;font-size:12.5px;min-width:22px;height:22px;padding-inline:6.5px;background:#4f88f5;font-weight:710;line-height:1}\n#amt .pinnedChat{color:#92919e;transform:rotate(36deg);flex:none}\n#amt .pinnedChat svg{fill:currentColor}\n/* Both people lists use the same avatar, type and divider metrics. */\n#amt .hubLine{display:flex;align-items:center;gap:6px;position:relative;min-height:var(--person-height)}\n#amt .hubLine:after{\n content:'';position:absolute;bottom:0;left:calc(var(--person-face) + var(--person-gap));right:calc(-1 * var(--hub-pad));\n height:1px;background:var(--list-rule);transform:scaleY(.7);pointer-events:none\n}\n#amt .hubLine:last-child:after,#amt .hubLine:has(+.hubGroup):after{display:none}\n#amt .hubLine .hubPerson{display:flex;flex:1;align-items:center;gap:var(--person-gap);min-height:var(--person-height);text-align:left}\n#amt .hubPerson>.ava{--av:var(--person-face)!important}\n#amt .hubLine strong{font-size:var(--list-name);font-weight:var(--list-weight);letter-spacing:-.32px;line-height:21px;color:#fff}\n#amt .hubLine .hubPerson small{display:flex;align-items:center;gap:4px;font-size:var(--person-note);font-weight:400;line-height:20px;letter-spacing:-.2px;color:var(--list-secondary)}\n#amt .hubLine time{color:var(--list-secondary);font-weight:400;font-size:var(--list-time);letter-spacing:-.18px;line-height:20px;font-variant-numeric:normal}\n#amt .callRows .lost :is(strong,small svg){color:var(--red)}\n#amt .callRows .hubQuick{margin-right:-5px;position:relative;isolation:isolate;color:var(--blue)}\n#amt .callRows .hubQuick::before{\n content:'';position:absolute;inset:5px;border-radius:50%;z-index:-1;background:#73a3f51a;\n box-shadow:inset 0 .75px .9px #bad7ff35,inset 0 -.5px .5px #91baff1c;\n transition:transform .32s cubic-bezier(.15,.83,.26,1.3),background-color .2s\n}\n#amt .callRows .hubQuick svg{transition:transform .32s cubic-bezier(.18,.83,.23,1.32)}\n#amt .callRows .hubQuick:active{opacity:1;transform:none}\n#amt .callRows .hubQuick:active::before{transform:scale(.92);background:#659cff38}\n#amt .callRows .hubQuick:active svg{transform:rotate(-10deg) scale(.93)}\n#amt .callRows .hubQuick[data-action$=\":video\"]:active svg{transform:scale(.9)}\n@media(hover:hover){#amt .callRows .hubQuick:hover::before{background:#75adff32}}\n#amt .hubGroup{font-size:15px;font-weight:var(--title-weight);letter-spacing:-.21px;color:var(--muted);padding:16px 0 3px}\n#amt .hubGroup:first-child{padding-top:13px}\n#amt .hubPane .ava.online:after{box-shadow:0 0 0 2px var(--page);background:#50d49e}\n#amt .chatRow .col{gap:2px}\n#amt .chatRow strong{font-size:16.5px;font-weight:730;letter-spacing:-.34px}\n#amt .chatRow time{font-size:12.5px;margin-left:auto;color:#9999a4;letter-spacing:0}\n#amt .chatRow.hasUnread time{color:#acaeb9}\n#amt .chatRow time svg{color:#76a9ff}\n#amt .chatRow .prv,#amt .chatRow.hasUnread .prv{color:#a5a4af;font-size:14.5px;line-height:19px;font-weight:510;white-space:normal;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow-wrap:anywhere;letter-spacing:-.15px}\n#amt .prv .previewAuthor{display:block;color:#edeaf1;white-space:nowrap;text-overflow:ellipsis;overflow:hidden}\n#amt .chatRow .prv .live{color:var(--blue)}\n#amt .chatRow .count{color:#fff;font-size:12.5px;min-width:22px;height:22px;padding-inline:6.5px;background:#4f88f5;font-weight:710;line-height:1}\n#amt .pinnedChat{color:#92919e;transform:rotate(36deg);flex:none}\n#amt .pinnedChat svg{fill:currentColor}\n/* Both people lists use the same avatar, type and divider metrics. */\n#amt .hubLine{display:flex;align-items:center;gap:6px;position:relative;min-height:var(--person-height)}\n#amt .hubLine:after{\n content:'';position:absolute;bottom:0;left:calc(var(--person-face) + var(--person-gap));right:calc(-1 * var(--hub-pad));\n height:1px;background:var(--list-rule);transform:scaleY(.7);pointer-events:none\n}\n#amt .hubLine:last-child:after,#amt .hubLine:has(+.hubGroup):after{display:none}\n#amt .hubLine .hubPerson{display:flex;flex:1;align-items:center;gap:var(--person-gap);min-height:var(--person-height);text-align:left}\n#amt .hubPerson>.ava{--av:var(--person-face)!important}\n#amt .hubLine strong{font-size:var(--list-name);font-weight:var(--list-weight);letter-spacing:-.32px;line-height:21px;color:#fff}\n#amt .hubLine .hubPerson small{display:flex;align-items:center;gap:4px;font-size:var(--person-note);font-weight:400;line-height:20px;letter-spacing:-.2px;color:var(--list-secondary)}\n#amt .hubLine time{color:var(--list-secondary);font-weight:400;font-size:var(--list-time);letter-spacing:-.18px;line-height:20px;font-variant-numeric:normal}\n#amt .callRows .lost :is(strong,small svg){color:var(--red)}\n#amt .callRows .hubQuick{margin-right:-5px;position:relative;isolation:isolate;color:var(--blue)}\n#amt .callRows .hubQuick::before{\n content:'';position:absolute;inset:5px;border-radius:50%;z-index:-1;background:#73a3f51a;\n box-shadow:inset 0 .75px .9px #bad7ff35,inset 0 -.5px .5px #91baff1c;\n transition:transform .32s cubic-bezier(.15,.83,.26,1.3),background-color .2s\n}\n#amt .callRows .hubQuick svg{transition:transform .32s cubic-bezier(.18,.83,.23,1.32)}\n#amt .callRows .hubQuick:active{opacity:1;transform:none}\n#amt .callRows .hubQuick:active::before{transform:scale(.92);background:#659cff38}\n#amt .callRows .hubQuick:active svg{transform:rotate(-10deg) scale(.93)}\n#amt .callRows .hubQuick[data-action$=\":video\"]:active svg{transform:scale(.9)}\n@media(hover:hover){#amt .callRows .hubQuick:hover::before{background:#75adff32}}\n#amt .hubGroup{font-size:15px;font-weight:var(--title-weight);letter-spacing:-.21px;color:var(--muted);padding:16px 0 3px}\n#amt .hubGroup:first-child{padding-top:13px}\n --page:var(--header);display:flex;align-items:flex-start;justify-content:space-evenly;overflow-x:auto;\n scrollbar-width:none;gap:8px;margin:6px -8px -4px;padding:8px;overscroll-behavior-x:contain\n}\n#amt .hubPane .ava.online:after{width:21%;height:21%;background:#40bc86}\n#amt :is(.callFilter,.contactFilter){\n position:relative;height:var(--list-control);padding:3px;border-radius:25px;\n touch-action:pan-y pinch-zoom;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none\n}\n#amt :is(.callFilter,.contactFilter) .tabItems{grid-template-columns:repeat(2,minmax(0,1fr))}\n#amt :is(.callFilter,.contactFilter) .filterLens{\n top:3px;bottom:3px;left:3px;width:calc(50% - 3px);transform:translate3d(0,0,0)\n}\n#amt :is(.callFilter,.contactFilter) button{\n position:relative;font-size:15px;font-weight:var(--label-weight);letter-spacing:-.25px;white-space:nowrap;\n border-radius:24px;gap:6px;color:#ceced3;touch-action:pan-y pinch-zoom;transition:color .14s\n}\n#amt :is(.callFilter,.contactFilter) button:active{transform:none;opacity:1}\n#amt :is(.callFilter,.contactFilter):not(.isLifting) [aria-pressed=true],#amt :is(.callFilter,.contactFilter) .isTarget{color:#fff}\n#amt :is(.callFilter,.contactFilter).isLifting button{cursor:grabbing}\n#amt .callFilter b{\n font-size:12px;font-weight:560;line-height:18px;min-width:18px;text-align:center;padding-inline:5px;\n border-radius:12px;letter-spacing:0;background:#ff565737;color:#ff9698\n}\n#amt .callFilter :is([aria-pressed=true],.isTarget) b{background:#ff5657;color:white}\n@container directory (width < 356px){\n #amt .hubScroll{--person-face:46px;--person-gap:10px;--person-height:64px;--person-note:14px;--list-name:16px;--list-time:13px}\n #amt :is(.callFilter,.contactFilter) button{font-size:14px;gap:4px}\n}\n@container directory (width < 324px){\n #amt .callFilter button{font-size:13px;gap:3px}\n #amt .callFilter b{font-size:11px;line-height:16px;min-width:16px;padding-inline:4px}\n}\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt :is(.callFilter,.contactFilter){background:#38383b;backdrop-filter:none;-webkit-backdrop-filter:none}\n}\n#amt .directoryLink{min-height:44px;padding-inline:18px;border-radius:24px;margin:auto}\n#amt .hubProfile{display:grid;place-items:center;gap:6px;text-align:center;padding:12px 0 4px}\n#amt .hubProfile h2{font-size:25px;letter-spacing:-.8px;overflow-wrap:anywhere;max-width:100%;margin-top:5px}\n#amt .hubProfile small{font-size:13px}\n#amt .profileActions{display:flex}\n#amt .profileAction{flex-direction:column}\n#amt .logGlyph{width:44px;height:44px;display:grid;place-items:center;background:#ffffff0c;border-radius:50%}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n /* One stationary rail for all three built-in tabs. */\n #amt .layout[data-view=chats] .inbox,#amt .layout.withList .hubPane{--hub-pad:13px;--list-name:16px}\n #amt .layout.withList .hubPane{flex:0 0 var(--team-list);min-width:0;border-right:1px solid var(--line)}\n #amt .layout.withList .hubDetail{display:flex;flex:1}\n #amt .roomBase{display:flex;position:absolute;inset:0 0 0 var(--team-list);isolation:isolate;pointer-events:none}\n #amt .withList .hubLine:has(.hubPerson[aria-current=true]){\n   margin-inline:calc(-1 * var(--hub-pad));padding-inline:var(--hub-pad);background:#40628a42;border-radius:18px\n }\n #amt .withList .hubLine:has(.hubPerson[aria-current=true]):after{display:none}\n #amt .withList .hubLine:has(.hubPerson[aria-current=true]) .ava.online:after{box-shadow:0 0 0 2px #111922}\n #amt .chatRow{--face:47px;gap:10px;padding-block:10px}\n #amt .chatRow .prv{font-size:13.6px}\n #amt .chatRow strong{font-size:15px}\n #amt .editRooms{font-size:13px;padding:0 10px}\n}\n@container amteam (width < 700px) or (aspect-ratio < 1/1){\n #amt .layout.inside:not(.revealing,.enteringRoom) .hubDock{display:none}\n #amt .layout.inside:is(.revealing,.enteringRoom) .room{z-index:4}\n #amt .layout.inside:is(.revealing,.enteringRoom) .hubDock{pointer-events:none}\n}\n@container amteam (max-width:354px){\n #amt .editRooms{font-size:13px;padding-inline:10px}\n #amt .chatRow{--face:48px;min-height:72px;gap:10px}\n #amt .chatRow .prv{font-size:13.5px}\n #amt .chatRow strong{font-size:15.5px}\n}\n@container amteam (max-width:359px){\n #amt .layout[data-view=chats] .inbox,#amt .hubPane:has(>.hubHead){--hub-pad:12px;--list-name:16px}\n}\n@container amteam (max-height:510px){\n #amt .layout{--list-control:36px;--list-space:5px}\n #amt :is(.layout,.playBar){--list-head:48px}\n #amt .layout .ibhead,#amt .hubHead{padding-block:4px}\n #amt .hubScroll,#amt .layout .rows{padding-bottom:70px}\n}\n@container amteam (max-height:380px){\n #amt .callRows{--person-face:44px;--person-height:58px}\n #amt .callRows .hubGroup{font-size:14px;padding-block:6px 0}\n}\n@media(prefers-reduced-motion:reduce){#amt .layout *,#amt .layout *:before,#amt .layout *:after{animation:none!important;transition:none!important}}\n\n#amt .rows{overflow-x:hidden}\n#amt .rows .chatRow{transition:background .22s,transform .28s cubic-bezier(.15,.83,.26,1)}\n#amt .room{background:radial-gradient(ellipse at 87% 1%,#221931,transparent 58%),radial-gradient(ellipse at 0% 85%,#101934,transparent 70%),#08080e}\n#amt .paper{filter:hue-rotate(210deg) saturate(1.6);opacity:.73}\n#amt .bub{background:linear-gradient(125deg,#2c293a,#282634);color:#fcfbff}\n#amt .line:not(.self) .bub.voice{background:linear-gradient(120deg,#302c41,#272535);box-shadow:inset 0 1px 0 #ffffff0f}\n#amt .self .bub{background:linear-gradient(138deg,#7853f0 0%,#4a66f4 90%);color:white;box-shadow:inset 0 1px #ffffff18,0 1px 4px #03071e20}\n#amt .bub time{color:#bbb7cb}\n#amt .self time{color:#e1e4ff}\n#amt .self time svg{color:#fff}\n#amt .line .quote,#amt .lifted .quote{font-size:13px;border-radius:8px;background:#a5baff17}\n#amt .quote:before{background:#96bfff}\n#amt .quote strong{color:#a7cbff}\n#amt .self .quote{background:#fff2}\n#amt .self .quote strong{color:#fff}\n#amt .self .quote:before{background:#fff}\n/* Keep glass in the composer on a single painted surface. A live backdrop\n   behind a moving SVG or caret can leave a rectangular seam on WebKit. */\n#amt .compose>.glass{-webkit-backdrop-filter:none;backdrop-filter:none;background:#272735ed}\n#amt .compose .write{background:#2c2e3eed}\n#amt .compose .write:focus-within{background-color:#323548f2;box-shadow:var(--halo)}\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt .compose>.glass,#amt .compose .write:focus-within{background:#333544}\n}\n#amt .compose .refSource:before{background:#599aff}\n#amt .compose .refSource strong{color:#7db2ff}\n#amt .compose .refSource{font-size:13.6px}\n#amt .mic{color:white}\n#amt .entry{caret-color:var(--blue)}\n#amt .send{background:linear-gradient(155deg,#66aaff,#427bfc);color:#fff}\n#amt .blink .bub{animation:amtFound 1.65s both}\n#amt .blink{isolation:isolate}\n#amt .blink:after{content:'';position:absolute;z-index:-1;inset:-3px -14px;background:#639eff36;pointer-events:none;animation:amtPulseRow 1.65s both}\n@keyframes amtPulseRow{0%,100%{opacity:0}27%,58%{opacity:1}}\n@keyframes amtFound{25%,62%{box-shadow:0 0 0 1.6px #9dc5ffb3,0 0 20px #5e87ff40}}\n@media(prefers-reduced-motion:reduce){#amt .line.blink .bub{box-shadow:0 0 0 2px #98bfff}}\n\n#amt .ava:has(>img){position:relative}\n#amt .ava>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:inherit}\n#amt .layout .chatRow .ava:not(.ga),#amt .hubPerson .ava{color:#fff}\n#amt .layout .editRooms,#amt .layout .newChat{min-height:44px}\n#amt .ibhead h1{max-width:100%}\n#amt .layout .rows .chatRow{overflow:visible}\n#amt .layout .rows .chatRow .col{overflow:hidden}\n#amt .layout .rows .chatRow .row{min-width:0}\n#amt .layout .chatRow .count{flex:none}\n#amt .layout .chatRow .prv em{margin-right:3px}\n\n\n\n\n/* Keep the dividers and hit targets in place while the conversation moves. */\n#amt .swipeRow{position:relative;overflow:hidden;isolation:isolate;touch-action:pan-y;--swSize:64px}\n#amt :is(.rows,.fdAdjacent) .swipeRow>.chatRow{--swFill:0;display:flex;position:relative;z-index:1;gap:12px;transition:transform .32s cubic-bezier(.16,.84,.21,1),box-shadow .24s,border-radius .24s,background-color .2s}\n#amt .swipeRow:not(:last-child)>.chatRow::after{display:block;bottom:0;left:calc(var(--face) + var(--hub-pad) + 12px);right:0;height:1px;transform:scaleY(.5);transform-origin:bottom;background:#e6e9ff52;transition:opacity .15s}\n#amt .swipeRow.sliding>.chatRow:after,#amt .swipeRow:has(+.sliding)>.chatRow:after{opacity:0}\n#amt .swipeRow.sliding>.chatRow{box-shadow:inset 0 0 0 1px rgb(225 232 255 / calc(.13 * var(--swFill))),inset 0 1px 0 rgb(255 255 255 / calc(.045 * var(--swFill)));border-radius:calc(26px * var(--swFill));background:rgb(111 115 131 / calc(.17 * var(--swFill)));opacity:1}\n#amt .rows .swActions{display:flex;position:absolute;align-items:center;justify-content:center;height:100%;top:0;pointer-events:none}\n#amt .rows .swActions.left{left:4px}\n#amt .rows .swActions.right{right:4px}\n#amt .rows .swActions:not([inert]){pointer-events:auto}\n#amt .rows .swAction{height:100%;width:var(--swSize);gap:4px;flex-direction:column;opacity:0;line-height:13px;font-size:clamp(10px,2.7cqw,11px);font-weight:550;letter-spacing:-.24px;color:#b9bac6;border-radius:20px;transform:scale(.15);transition:transform .32s cubic-bezier(.17,.8,.25,1.15),opacity .18s}\n#amt .rows .swCircle{width:clamp(44px,calc(var(--swSize) - 13px),50px);aspect-ratio:1;display:grid;place-items:center;border-radius:50%;background:linear-gradient(160deg,#ffffff1f,transparent 58%),var(--swColor,#606268);color:white;box-shadow:inset 0 1px 1px #fff3,inset 0 0 0 1px #fff1;transition:transform .16s,opacity .16s}\n#amt .swAction:active .swCircle{transform:scale(.9);opacity:.83}\n#amt .swipeRow.dragging>.chatRow,#amt .swipeRow.dragging .swAction{transition:none!important}\n#amt .swPin{--swColor:#36a650}\n#amt .swPin[aria-pressed=true]{--swColor:#4b81dd}\n#amt .swDelete{--swColor:#cf3634}\n#amt .swMute{--swColor:#c78128}\n#amt .swRead svg,#amt .swPin:not([aria-pressed=true]) svg{fill:currentColor}\n#amt .rowMuted{color:#8f909d;flex:none;margin-left:-2px}\n#amt .swipeRow:has(.rowMuted) .count{background:#626570}\n#amt .chatRow .rowUnread.dot{min-width:11px;width:11px;height:11px;padding:0}\n#amt .archiveLine{width:100%;justify-content:flex-start;gap:13px;min-height:57px;padding:6px var(--hub-pad);font-size:15px;letter-spacing:-.35px}\n#amt .archiveLine>i{background:linear-gradient(145deg,#454a5d,#252836);color:#e0e7fd;border-radius:50%;width:39px;height:39px;display:grid;place-items:center;margin-inline:6px}\n#amt .archiveLine>b{margin-left:auto;color:#acabb7;font-size:13px;font-weight:600}\n#amt .archiveLine>svg{color:#a1a1b0}\n#amt .ibhead .archiveBack{justify-self:start}\n#amt .inbox.archived .chatFaces,#amt .inbox.archived .newChat,#amt .inbox.archived .editRooms,#amt .inbox:not(.archived) .archiveBack{display:none}\n#amt .rows{overscroll-behavior-x:none}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .swipeRow .swAction{font-size:10px}\n}\n@media (prefers-reduced-motion:reduce){\n #amt :is(.rows,.fdAdjacent) .swipeRow>.chatRow,#amt .rows .swAction,#amt .swCircle{transition:none!important}\n}\n\n/* Sorting is specific to contacts. Profile rows and filters use hub.css. */\n#amt .contactTools{display:flex;align-items:center;gap:7px}\n#amt .contactTools .contactFilter{flex:1}\n#amt .contactFilter b{\n font-size:12px;line-height:18px;min-width:18px;text-align:center;padding:0 4px;\n border-radius:12px;font-weight:500;letter-spacing:0;color:#fff;background:#ffffff25;transition:background .18s\n}\n#amt .contactFilter :is([aria-pressed=true],.isTarget) b{background:var(--action)}\n#amt .orderLabel{\n display:grid;place-items:center;position:relative;width:var(--list-control);height:var(--list-control);border-radius:50%;\n color:#f1f1f4;transition:transform .23s\n}\n#amt .orderLabel:active{transform:scale(.95)}\n#amt .orderLabel.sorted{color:var(--blue)}\n#amt .contactOrder{position:absolute;inset:50% auto auto 50%;transform:translate(-50%,-50%);width:44px;height:44px;opacity:0;cursor:pointer;font-size:16px}\n#amt .orderLabel:has(:focus-visible){outline:2px solid var(--blue);outline-offset:2px}\n#amt .accountIdentity strong{font-size:16.5px;font-weight:var(--title-weight);letter-spacing:-.34px}\n#amt .accountIdentity small{font-size:13px;font-weight:530;line-height:1.45;letter-spacing:-.15px;color:#adaeba}\n#amt .accountForm{min-height:0;max-width:100%;overflow:auto;overscroll-behavior:contain;scrollbar-width:none;padding:1px 2px 2px}\n#amt .accountIdentity{display:flex;align-items:center;text-align:left;gap:11px;width:100%;padding:0 5px 16px}\n#amt .accountIdentity>.copyGlyph{color:var(--blue);margin:0 6px 0 auto}\n#amt .accountLabel{display:block;color:#ceced8;font-size:13px;font-weight:585}\n#amt .accountLabel>span:first-child{padding-left:6px}\n#amt .accountField{margin-top:7px;display:flex;align-items:center;gap:2px;min-height:48px;padding-inline:14px;background:#0d0e1270;box-shadow:inset 0 0 0 1px #ffffff13;border-radius:16px;transition:box-shadow .16s}\n#amt .accountField:focus-within{box-shadow:inset 0 0 0 1.5px #69a6ff}\n#amt .accountField:has([aria-invalid=true]){box-shadow:inset 0 0 0 1.5px var(--red)}\n#amt .accountField i{font-style:normal;color:var(--blue);font-size:16px;font-weight:670}\n#amt .accountField .accountInput{font-size:16px;flex:1;align-self:stretch;color:#f5f5f8;caret-color:var(--blue);outline:none;min-width:0}\n#amt .accountHelp,#amt .accountError{display:block;padding:7px 6px 0;min-height:40px;color:#afafbd;line-height:1.4;font-size:12px}\n#amt .accountError{color:var(--red)}\n#amt .accountSave{margin-top:12px;min-height:46px;width:100%;border-radius:26px;font-size:15px;font-weight:var(--label-weight);color:#fff;background:var(--action);box-shadow:inset 0 1px 0 #ffffff34}\n#amt .accountSave:disabled{background:#ffffff12;color:#b5b6c3;opacity:1;box-shadow:none}\n@container amteam (max-height:430px){\n #amt .accountIdentity{padding-bottom:8px}\n #amt .accountIdentity .ava{--av:38px!important}\n #amt .accountSave{margin-top:5px}\n}\n\n/* Invitations are a single, inset item below the folder rail. */\n#amt .inbox>.invShelf{flex:none;touch-action:pan-y pinch-zoom;padding:0 var(--hub-pad) 10px;background:var(--header)}\n#amt .invShelf .invRow.invBundle{\n width:100%;margin:0;padding:8px 14px 8px 9px;\n text-align:left;gap:11px;min-height:58px;border-radius:22px;background:#ffffff0e;color:#fafafa;\n box-shadow:inset 0 1px 1px #ffffff1a,inset 0 0 0 .6px #ffffff0f\n}\n#amt .invRow .invFaces{position:relative;display:grid;place-items:center;flex:none;width:42px;height:42px;color:#84b7ff;border-radius:50%;background:#437fea29}\n#amt .invRow .invMail{\n position:absolute;bottom:-1px;right:-2px;display:grid;place-items:center;background:var(--action);\n width:18px;height:18px;border-radius:50%;box-shadow:0 0 0 2px #28282a;color:white\n}\n#amt .invRow .invSummary{flex:1;display:grid;grid-template-columns:minmax(0,1fr);gap:1px}\n#amt .invRow .invSummary strong{font-size:16px;line-height:20px;font-weight:550;letter-spacing:-.24px}\n#amt .invRow .invSummary small{font-size:14px;line-height:18px;font-weight:400;color:#b4b4ba;letter-spacing:-.15px}\n#amt .invRow.invBundle b{border-radius:20px;padding:0 6px;min-width:21px;font-weight:550;line-height:21px;text-align:center;background:var(--action);color:white}\n#amt .invRow.invBundle>svg{color:#9999a2;stroke-width:2.35;transition:transform .23s}\n#amt .invShelf .invRow.invBundle:active{opacity:1;transform:none;background-color:#303034}\n#amt .invBundle:active>svg{transform:translateX(2px)}\n\n@container amteam (max-height:510px){\n #amt .inbox>.invShelf{padding-bottom:6px}\n #amt .invShelf .invRow.invBundle{min-height:44px;padding:4px 11px 4px 7px;gap:8px}\n #amt .invShelf .invFaces{zoom:.8}\n #amt .invShelf .invSummary{gap:0}\n #amt .invShelf .invSummary strong{font-size:15px;line-height:18px}\n #amt .invShelf .invSummary small{font-size:13px;line-height:17px}\n}\n@container amteam (max-height:350px){\n #amt .invShelf .invRow.invBundle{min-height:36px;padding-block:2px}\n #amt .invShelf .invFaces{zoom:.7}\n #amt .invShelf .invSummary small{display:none}\n}\n\n/* The sidebar stays usable in split view. No scrim covers the list. */\n#amt .overlay.invStage{\n container:invStage / size;overflow:hidden;padding:0;display:block;background:var(--bg);\n -webkit-backdrop-filter:none;backdrop-filter:none;\n --ivt:var(--team-top,env(safe-area-inset-top,0px));--ivb:var(--team-bottom,env(safe-area-inset-bottom,0px))\n}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .overlay.invStage{left:var(--team-list)}\n}\n#amt .invQueue,#amt .invPreview{\n position:absolute;inset:0;display:flex;flex-direction:column;isolation:isolate;overflow:hidden;\n padding-block:var(--ivt) var(--ivb);outline:none\n}\n#amt .invQueueTop{display:grid;grid-template-columns:44px 1fr 44px;align-items:center;padding:11px 15px}\n#amt .invQueueTop h2{font-size:var(--title-size);font-weight:var(--title-weight);letter-spacing:-.36px;text-align:center}\n#amt .invDeck{margin:8px auto;width:min(560px,100% - 28px);background:var(--surface);border-radius:23px}\n#amt .invDeck .invite.invCard{position:relative;padding:0 15px;width:100%;text-align:left;background:none;border:0}\n#amt .invDeck .invCard+.invCard:before{content:'';position:absolute;inset:0 0 auto 72px;height:.6px;background:#ffffff20}\n#amt .invDeck .invCard:active{background:#ffffff0b;transform:none}\n#amt .invHeading{display:flex;align-items:center;gap:12px;padding-block:12px;width:100%}\n#amt .invHeading>div{flex:1}\n#amt .invHeading>svg{color:#90909a}\n#amt .invCard .ava{margin:0}\n#amt .invCard h3{margin:0;font-size:16px;line-height:20px;font-weight:570;overflow-wrap:anywhere}\n#amt .invCard p{padding:0;font-size:14px;line-height:18px;font-weight:400;margin:2px 0 0;overflow-wrap:anywhere;color:#ababaf}\n\n/* Match the chat's wallpaper and floating controls. Preview and chat use\n   different selectors so the preview cannot acquire normal chat actions. */\n#amt .invPreview{background:var(--tBackground);--tSky:#0c0a14;--tBubble:#26252ff5;--tMuted:#aeabbc}\n#amt .invPreview[data-wallpaper]>.paper{opacity:.15}\n#amt .invPreview .previewHead{padding-inline:clamp(11px,3.8cqw,20px)}\n#amt .previewHead .invTitle,#amt .previewHead .invPhoto{display:grid;place-items:center}\n#amt .previewHead .invTitle{grid-column:2;padding:4px 15px;grid-template-columns:minmax(0,1fr);width:clamp(176px,50cqw,232px);max-width:calc(100cqw - 106px)}\n#amt .invTitle strong{max-width:100%;font-size:17px;font-weight:580;letter-spacing:-.3px;line-height:20px}\n#amt .invTitle small{font-size:12px;line-height:15px;letter-spacing:-.08px;color:#b9b8c2}\n#amt .previewHead .invPhoto{grid-column:3;width:44px;justify-self:end}\n#amt .previewHead .invReturn{justify-self:start;width:44px}\n#amt .previewLog{\n width:100%;display:flex;flex-direction:column;flex:1;padding:12px max(12px,50% - 330px);\n mask-image:linear-gradient(transparent,black 10px,black calc(100% - 6px),transparent);\n -webkit-mask-image:linear-gradient(transparent,black 10px,black calc(100% - 6px),transparent)\n}\n#amt .previewLog>*{flex:none}\n#amt .previewLog>*:first-child{margin-top:auto}\n#amt .previewLog .blank{margin-block:auto}\n#amt .previewDate{align-self:center;background:#302d3894;color:#eceaf3;border-radius:20px;font-weight:500;line-height:16px;font-size:13px;padding:3px 11px;margin:12px 0 4px}\n#amt .invMsg{display:flex;gap:7px;align-items:flex-end;margin-top:2px}\n#amt .invMsg.start{margin-top:7px}\n#amt .invMsg:not(.tail):before{content:'';width:32px;flex:none}\n#amt .invMsg .bub{max-width:min(86%,490px);border-radius:6px 18px 18px 6px;padding:6px 11px;line-height:22px;cursor:default}\n#amt .invMsg.start .bub{border-top-left-radius:18px}\n#amt .invMsg.tail .bub{border-bottom-left-radius:5px}\n#amt .invMsg.tail .bub:before{\n content:'';position:absolute;bottom:0;left:-5px;width:9px;height:10px;\n background:var(--tBubble);clip-path:path('M5 0Q5 7 0 10Q5 10 9 9L9 0Z')\n}\n#amt .invMsg b{display:block;color:#86b8ff;font-size:14px;line-height:18px;font-weight:500;letter-spacing:-.17px}\n#amt .invMsg .bub time{margin:6px 0 -1px 8px}\n#amt .invFile{display:flex;gap:6px;align-items:center;font-size:14px;padding:5px 0}\n/* The last message rests above the controls. While scrolling, the log\n   runs under the glass so it samples the actual content. */\n#amt .invPreview:has(.invDecision:not([hidden])) .previewLog{padding-bottom:calc(var(--tray-height,111px) + 6px)}\n#amt .invDecision{position:absolute;inset:auto 0 var(--ivb);padding:4px 12px 13px}\n#amt .invTray{\n border-radius:29px;width:min(100%,416px);margin:auto;padding:10px 8px 8px;\n}\n#amt .invBy{display:flex;justify-content:center;align-items:center;gap:7px;font-size:14px;color:#c1c1c8;letter-spacing:-.15px;margin:0 7px 9px}\n#amt .invBy bdi{color:white;font-weight:540}\n#amt .invChoices{display:flex;gap:8px}\n#amt .invChoices button{flex:1;min-height:44px;border-radius:24px;line-height:20px;font-size:16px;font-weight:500;letter-spacing:-.24px;box-shadow:inset 0 .8px .8px #fff2}\n#amt .invChoices .quiet{color:#f4f4f8;background:#ffffff18}\n#amt .invChoices .primary{color:white;background:var(--action)}\n#amt .previewRetry{margin:auto;min-height:44px;padding-inline:24px;border-radius:22px}\n@container invStage (max-height:490px){\n #amt .invPreview{--tray-height:63px}\n #amt .invDecision{padding-block:3px 6px}\n #amt .invTray{display:flex;align-items:center;width:min(100%,600px);padding:5px}\n #amt .invBy{flex:1;margin:0 9px;font-size:13px}\n #amt .invChoices{flex:1.55;gap:5px}\n #amt .invChoices button{font-size:14px}\n #amt .previewHead{padding-block:5px;min-height:54px}\n}\n\n/* Keep the library unpositioned so the viewer uses its .profileScreen as a frame. */\n#amt .personLibrary{min-width:0;width:100%;padding-block:16px 18px;--shInk:#fcfcfe;--shHint:#a6a6af;--shBlue:var(--pBlue,#559dfb)}\n@container amteam (max-height:490px) and (min-width:620px){#amt .personLibrary{padding-top:3px}}\n#amt .personLibrary .shTabs{\n position:relative;width:min(94%,418px);margin:0 auto 15px;padding:3px;height:44px;\n border-radius:99px;isolation:isolate;overflow:clip;touch-action:pan-y;\n user-select:none;-webkit-user-select:none;-webkit-touch-callout:none\n}\n#amt .personLibrary .shTabs .tabItems{display:flex}\n#amt .personLibrary .shTabs .tabLens{inset:3px auto 3px 3px;transform:none;width:0}\n#amt .personLibrary .shTabs:is(.isLifting,.isTravelling) .tabLens{will-change:transform}\n#amt .personLibrary .shTab{\n flex:1 1 auto;padding:0 2px;color:#ebebef;white-space:nowrap;letter-spacing:-.24px;line-height:1.15;\n font-family:-apple-system,BlinkMacSystemFont,system-ui,sans-serif;font-weight:500;border-radius:99px;touch-action:pan-y\n}\n#amt .personLibrary .shTabs:not(.isLifting) [aria-selected=true],#amt .personLibrary .shTab.isTarget{color:#fff}\n#amt .personLibrary .shTab:active{transform:none;opacity:1}\n#amt .personLibrary .shTabs.isLifting .shTab{cursor:grabbing}\n#amt .personLibrary .shEmpty{font-size:14px;color:var(--shHint);display:grid;place-items:center;min-height:110px;text-align:center;padding:20px}\n#amt .personLibrary .shGrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.5px}\n#amt .personLibrary .shTile{\n aspect-ratio:1;width:100%;position:relative;overflow:hidden;color:var(--shHint);background:linear-gradient(130deg,#232326,#19191b);\n transition:opacity .15s,transform .15s\n}\n#amt .personLibrary .shTile:active{transform:scale(.975)}\n#amt .personLibrary .shTile :is(img,video){position:absolute;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none;animation:teamSharedIn .19s ease-out}\n#amt .personLibrary .shTile:has(:is(img,video))>svg{visibility:hidden}\n#amt .personLibrary .shTile>span{display:flex;align-items:center;gap:3px;color:white;position:absolute;inset:auto 0 0;text-shadow:0 1px 2px #0007;padding:15px 7px 6px;background:linear-gradient(transparent,#0006)}\n#amt .personLibrary .shTile>span small{color:white;font-size:12px;line-height:1.2;font-weight:645;font-variant-numeric:tabular-nums}\n#amt .personLibrary .shTile>span svg{fill:currentColor}\n#amt .personLibrary .shRow{display:flex;align-items:center;gap:3px;min-height:68px;padding:8px 1px 8px 13px;color:var(--shInk)}\n#amt .personLibrary .shBody:not(.shGrid){margin-inline:clamp(7px,3cqw,17px)}\n#amt .personLibrary .shBody:not(.shGrid)>:is(.shClip,.shRow){background:#1e1e21}\n#amt .personLibrary .shBody:not(.shGrid)>:first-child{border-top-left-radius:22px;border-top-right-radius:22px}\n#amt .personLibrary .shBody:not(.shGrid)>:last-child{border-bottom-left-radius:22px;border-bottom-right-radius:22px}\n#amt .personLibrary .shBody:not(.shGrid)>*+*{border-top:1px solid #ffffff0d}\n#amt .personLibrary .shPrimary{display:flex;flex:1;align-items:center;min-width:0;text-align:left;gap:11px;text-decoration:none;color:inherit;padding-block:4px;touch-action:manipulation}\n#amt .personLibrary .shPrimary>svg{color:var(--shBlue)}\n#amt .personLibrary :is(.shLetter,.shListen){display:grid;place-items:center;background:#308bff22;color:var(--shBlue);width:43px;height:43px;flex:none;border-radius:13px;font-size:19px;font-weight:660}\n#amt .personLibrary :is(.shInfo,.shTrack){display:flex;flex-direction:column;justify-content:center;flex:1;gap:3px;min-width:0}\n#amt .personLibrary :is(.shInfo,.shTrack) :is(b,small){display:block;font-size:14px;letter-spacing:-.22px;font-weight:600;line-height:1.35;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}\n#amt .personLibrary :is(.shInfo,.shTrack) small{font-weight:500;font-size:12px;letter-spacing:-.1px;color:var(--shHint);font-variant-numeric:tabular-nums}\n#amt .personLibrary .shJump{width:37px;min-height:46px;align-self:stretch;color:#919197;flex:none}\n#amt .personLibrary .shListen{border-radius:50%;background:#3587f6;color:white;margin-right:8px}\n#amt .personLibrary .shListen svg{fill:currentColor}\n#amt .personLibrary .shListen[aria-pressed=false] svg{transform:translateX(1px)}\n#amt .personLibrary .shListen[data-busy]{opacity:.64}\n#amt .personLibrary .shTrack{gap:0}\n#amt .personLibrary .shTrack>div{display:flex;align-items:center;gap:8px}\n#amt .personLibrary .shTrack small{flex:none}\n#amt .personLibrary .shTrack input{\n --p:var(--played,0%);appearance:none;-webkit-appearance:none;min-width:0;width:100%;border-radius:10px;height:26px;\n background:linear-gradient(to right,var(--shBlue) var(--p),#ffffff36 var(--p)) center/100% 3px no-repeat;touch-action:pan-y\n}\n#amt .personLibrary .shTrack input::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;background:var(--shBlue);width:11px;height:11px;border-radius:50%}\n#amt .personLibrary .shTrack input::-moz-range-thumb{background:var(--shBlue);width:11px;height:11px;border:0;border-radius:50%}\n#amt .personLibrary .shLetters{position:relative;border-radius:12px;min-height:44px;min-width:40px;font-size:15px;gap:0;font-weight:650;color:var(--shBlue)}\n#amt .personLibrary .shLetters:before{content:'';position:absolute;inset:6px 1px;border-radius:12px;background:#559dfb16}\n#amt .personLibrary .shLetters svg{transition:transform .2s}\n#amt .personLibrary .shLetters[aria-expanded=true] svg{transform:rotate(180deg)}\n#amt .personLibrary :is(.shCaption,.shTranscript){display:block;padding:0 18px 16px 16px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.5;animation:teamSharedIn .19s ease-out}\n#amt .personLibrary .shTranscript{font-size:14px}\n#amt .personLibrary .shViewer{\n position:absolute;inset:0;z-index:6;background:#050508fa;color:white;display:flex;flex-direction:column;align-items:stretch;\n padding:calc(10px + var(--pTop,env(safe-area-inset-top,0px))) 0 calc(10px + var(--pBottom,env(safe-area-inset-bottom,0px)));\n animation:teamSharedIn .21s ease-out;overscroll-behavior:contain;touch-action:pinch-zoom\n}\n#amt .personLibrary .shTools{display:flex;align-items:center;justify-content:space-between;margin:0 12px 10px}\n#amt .personLibrary .shTools small{font-size:13px;color:#e2e2e9}\n#amt .personLibrary :is(.shClose,.shSave,.shOrigin){border-radius:99px;background:#ffffff16;color:white;min-width:44px;height:44px;flex:none}\n#amt .personLibrary .shOrigin{font-size:14px;margin:10px auto 0;padding-inline:18px 11px}\n#amt .personLibrary .shStage{display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:minmax(0,1fr);place-items:center;min-height:0;flex:1;font-size:14px;color:var(--shHint)}\n#amt .personLibrary .shStage :is(img,video){width:100%;height:100%;object-fit:contain;animation:teamSharedIn .18s ease-out}\n@keyframes teamSharedIn{from{opacity:0}to{opacity:1}}\n@media(prefers-reduced-motion:reduce){\n #amt .personLibrary .shLetters svg{transition:none}\n #amt .personLibrary :is(.shViewer,.shTranscript,.shCaption),#amt .personLibrary :is(.shTile,.shStage) :is(img,video){animation:none}\n}\n\n#amt .profileScreen{\n position:absolute;z-index:12;inset:0;background:var(--bg);color:var(--text);isolation:isolate;overflow:hidden;container:personPage / size;\n --pTop:var(--team-top,env(safe-area-inset-top,0px));--pBottom:var(--team-bottom,env(safe-area-inset-bottom,0px));\n --pBlue:var(--blue);--pFill:var(--surface);--pSide:clamp(12px,3.8cqw,20px);touch-action:pan-y;\n}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .profileScreen{left:var(--team-list)}\n}\n#amt.dcMini .profileScreen{top:var(--dcTop);--pTop:0px}\n#amt .profileScroll{height:100%;padding-block:var(--pTop) var(--pBottom)}\n#amt .profileScroll,#amt .profileMenu{overscroll-behavior:contain;overflow:auto;scrollbar-width:none;overflow-anchor:none}\n#amt .profileScroll::-webkit-scrollbar{display:none}\n#amt .profileWrap{max-width:620px;margin-inline:auto}\n#amt .profileBack{width:44px;height:44px;border-radius:50%;position:absolute;top:calc(var(--pTop) + 12px);left:var(--detail-edge)}\n#amt .profileEdit{position:absolute;top:calc(var(--pTop) + 12px);right:var(--detail-edge)}\n#amt.pointerInput :is(.profileScreen,.groupProfile) button:focus-visible{outline:none}\n#amt .profileScreen .profileName{text-align:center;max-width:100%;overflow-wrap:anywhere}\n/* Editing reuses the portrait, scroll position and top controls of the profile. */\n#amt .profilePhoto{position:relative}\n#amt .personPhotoControls{position:absolute;inset:0}\n#amt .personEditor .profileBack{width:auto}\n#amt .personEditor .profileEdit{color:var(--pBlue)}\n#amt .personEditor :is(.profileName,.profileSeen,.profileActions,.profileData,.profileLibraryNotice,.personLibrary){display:none}\n#amt .personForm{padding:20px var(--pSide) 24px}\n#amt .personForm p{padding:9px 16px;color:var(--muted);font-size:13px}\n#amt .personForm :is(input,textarea){scroll-margin-block:68px 12px}\n#amt .personFields{background:var(--surface);padding-inline:16px;border-radius:21px}\n#amt .personFields+.personFields{margin-top:16px}\n#amt .personEditor .personFields :is(input,textarea,button){width:100%;display:flex;min-height:48px;outline-offset:2px}\n#amt .personEditor .personFields :is(input,textarea){outline:none;line-height:22px;padding-block:13px}\n#amt .personEditor .personFields textarea{resize:none;display:block}\n#amt .personFields input+input,#amt .personFields button+button{border-top:1px solid var(--line)}\n#amt .personPhotoTools{margin-top:10px}\n#amt .personPhotoTools button{color:var(--blue);justify-content:flex-start;font-size:16px;gap:12px}\n#amt .personNote{display:flex;align-items:flex-start}\n#amt .personNote b{white-space:pre-wrap;color:var(--text);max-width:100%}\n#amt .profileScreen .hubProfile{padding:calc(16px + min(1.7cqh,16px)) var(--pSide) 0;gap:0;display:flex;flex-direction:column;align-items:center}\n#amt .profilePhoto .ava{--av:clamp(76px,24.5cqw,105px)!important;font-size:clamp(28px,9cqw,41px)}\n#amt .profilePhoto .tone1:not([style*=\"background-image\"]){background-image:linear-gradient(155deg,#ff9858,#fd4768)}\n#amt .profileScreen .profileName{font-weight:var(--title-weight);font-size:clamp(23px,6.65cqw,29px);letter-spacing:-.88px;margin:12px 0 3px;padding:0 12px;line-height:1.2}\n#amt .profileSeen{font-size:clamp(13px,3.72cqw,15px);font-weight:400;color:var(--muted)}\n#amt .profileScreen .profileActions{\n width:100%;justify-content:center;gap:clamp(3px,1.3cqw,9px);margin:clamp(15px,3.1cqh,27px) 0 19px\n}\n#amt .profileScreen .profileAction{\n gap:7px;flex:0 1 77px;min-height:0;font-size:clamp(11px,3.2cqw,13px);line-height:16px;\n font-weight:450;letter-spacing:-.14px;color:var(--text)\n}\n#amt .profileIcon{\n width:clamp(44px,13cqw,52px);aspect-ratio:1;border-radius:50%;display:grid;place-items:center;\n transition:background-color .18s,transform .28s cubic-bezier(.16,.88,.25,1.38)\n}\n#amt .profileScreen .profileAction svg{color:inherit;transition:transform .32s cubic-bezier(.17,.8,.32,1.4)}\n#amt .profileScreen .profileAction:active{opacity:1;transform:none}\n#amt .profileAction:is(:active,[aria-expanded=true]) .profileIcon{background-color:#5075a74a;transform:scale(.92)}\n#amt .profileAction[data-profile=audio]:active svg{transform:rotate(-12deg)}\n#amt .profileAction[data-profile=message] span{font-size:clamp(10px,3.05cqw,13px);letter-spacing:-.22px}\n@media(hover:hover){#amt .profileAction:hover .profileIcon{background-color:#ffffff30}}\n@media(prefers-reduced-motion:reduce){#amt .profileScreen .profileAction :is(.profileIcon,svg){transition:none;transform:none}}\n#amt .profileData{background:var(--pFill);margin:0 var(--pSide);border-radius:21px;padding-inline:16px}\n#amt .profileDataLine{flex-direction:column;align-items:flex-start;gap:2px;min-height:63px;width:100%;padding:10px 27px 10px 0;position:relative;font-size:13px;font-weight:400;color:var(--muted)}\n#amt .profileDataLine+.profileDataLine{border-top:1px solid #ffffff15}\n#amt .profileDataLine b{font-size:16px;font-weight:450;letter-spacing:-.24px;color:var(--pBlue);overflow-wrap:anywhere;line-height:1.32}\n#amt .profileDataLine>.copyGlyph{position:absolute;right:1px;top:calc(50% - 9px);color:var(--pBlue)}\n#amt .profileLibraryNotice:not(:empty){text-align:center;font-size:14px;color:#a5a5b1;padding:20px 10px}\n#amt .profileShade{position:absolute;inset:0;z-index:8;display:grid;place-items:center;background:var(--glass-veil);padding:12px}\n#amt .profileShade.more{background:#05050b37}\n#amt .profileMenu{border-radius:var(--menu-radius);padding:17px;width:min(385px,100%);max-height:100%;text-align:center}\n#amt .profileShade.more .profileMenu{position:absolute;width:min(225px,96%);padding:3px 15px;transform-origin:88% 0}\n#amt .profileShade.more button{width:100%;min-height:48px;justify-content:flex-start;gap:11px;font-size:15px}\n#amt .profileShade.more button+button{border-top:1px solid #ffffff16}\n#amt .profileDanger{color:#ff7378}\n#amt .profileMenu h3{font-size:18px;letter-spacing:-.4px}\n#amt .profileMenu p{color:#cccbd5;margin:10px 0 16px;font-size:14px;line-height:1.5}\n#amt .profilePair{display:grid;grid-template-columns:1fr 1fr;gap:10px}\n#amt .profilePair button{min-height:44px;border-radius:23px;background:#fff1;font-weight:670}\n#amt .profileHint{position:absolute;z-index:12;inset:auto 10% calc(var(--pBottom) + 23px);text-align:center;padding:11px 15px;max-width:330px;margin:auto;border-radius:30px;font-size:13px;font-weight:640;pointer-events:none}\n@container personPage (max-height:490px) and (min-width:620px){\n #amt .profileWrap{display:grid;grid-template-columns:252px 1fr;gap:0 14px;align-items:start;max-width:760px;padding:8px 14px}\n #amt .profileScreen .hubProfile{grid-column:1;grid-row:1;padding:5px 0 0}\n #amt .personEditor :is(.profileName,.profileSeen){display:block}\n #amt .personForm{grid-column:2;grid-row:1;padding:57px 0 10px}\n #amt .profilePhoto .ava{--av:64px!important;font-size:24px}\n #amt .profileScreen .profileName{font-size:21px;margin-top:8px}\n #amt .profileScreen .profileActions{margin:12px 0;gap:4px}\n #amt .profileScreen .profileAction{min-height:52px;font-size:10px;border-radius:14px;gap:4px}\n #amt .profileScreen .profileIcon{width:44px}\n #amt .profileScreen .profileAction svg{width:20px;height:20px}\n #amt .profileAction[data-profile=message] span{font-size:9px}\n #amt .profileSeen{font-size:12px}\n #amt .profileData{grid-column:1;grid-row:2;margin:0}\n #amt .profileDataLine{min-height:51px;font-size:11px;padding-block:6px}\n #amt .profileDataLine b{font-size:14px}\n #amt .personLibrary{grid-column:2;grid-row:1/4;padding-top:3px}\n #amt .profileLibraryNotice{grid-column:1;grid-row:3}\n #amt :is(.profileBack,.profileEdit){top:calc(var(--pTop) + 8px)}\n}\n@container personPage (max-height:640px) and (width < 620px){\n #amt .profileScreen .hubProfile{padding-top:14px}\n #amt .profileScreen .profileActions{margin:16px 0}\n #amt .profileDataLine{min-height:53px;padding-block:6px}\n #amt .profileScreen .profileName{margin-top:7px}\n}\n@container personPage (max-width:315px){\n #amt .profileScreen .gpTextButton{padding-inline:10px;font-size:15px}\n #amt .personPhotoControls .gpClearPhoto{right:-10px}\n}\n\n/* Group details follow the bounds of the conversation, including in split view. */\n#amt .groupProfile{\n --gp-bg:var(--bg);--gp-card:var(--surface);--gp-line:var(--line);--gp-blue:var(--blue);\n --gp-top:var(--team-top,env(safe-area-inset-top,0px));--gp-bottom:var(--team-bottom,env(safe-area-inset-bottom,0px));\n position:absolute;inset:0;z-index:4;overflow:hidden;container:groupPage / size;\n color:#f7f8fa;background:var(--gp-bg);touch-action:pan-y pinch-zoom\n}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .groupProfile{left:var(--team-list)}\n}\n#amt .gpBase,#amt .gpEditor{position:absolute;inset:0;background:var(--gp-bg)}\n#amt .gpScroll,#amt .gpForm{height:100%;overflow:auto;overscroll-behavior:contain;scrollbar-width:none;overflow-anchor:none}\n#amt .gpScroll::-webkit-scrollbar,#amt .gpForm::-webkit-scrollbar{display:none}\n#amt .gpWrap{\n width:min(676px,100% - clamp(24px,8cqw,76px));margin:auto;\n padding-block:calc(var(--gp-top) + clamp(18px,3.8cqh,40px)) calc(var(--gp-bottom) + 32px)\n}\n#amt .gpBack{position:absolute;top:calc(var(--gp-top) + 12px);left:var(--detail-edge);z-index:2}\n#amt .gpEditAction{position:absolute;top:calc(var(--gp-top) + 12px);right:var(--detail-edge);z-index:2}\n#amt :is(.groupProfile,.profileScreen) .gpTextButton{height:44px;padding-inline:15px;border-radius:24px;font-size:16px;font-weight:400;letter-spacing:-.18px}\n#amt .gpPhoto{display:grid;place-items:center}\n#amt .gpPhoto .ava{--av:clamp(84px,min(24cqw,15cqh),120px)!important}\n#amt .gpPhoto svg{width:46%;height:46%}\n#amt .gpName,#amt .gpStatusLine{text-align:center}\n#amt .gpWrap .gpName{margin:15px 0 4px;line-height:1.21;letter-spacing:-.54px;font-size:clamp(20px,4.4cqw,23px);font-weight:620;overflow-wrap:anywhere;text-wrap:balance}\n#amt .gpStatusLine{font-size:14px;letter-spacing:-.12px;color:#a7afbc}\n#amt .gpActions{display:flex;justify-content:center;gap:clamp(12px,4cqw,24px);margin:clamp(15px,3.1cqh,27px) auto 19px}\n#amt .gpActions button{flex-direction:column;gap:7px;min-width:70px;font-size:13px;font-weight:450;line-height:16px}\n#amt .gpActions span{width:52px;height:52px;border-radius:50%;display:grid;place-items:center;transition:background .18s,transform .25s}\n#amt .gpActions button:active span{transform:scale(.92)}\n#amt .gpActions [aria-pressed=true] span{color:var(--gp-blue);background-color:#5075a74a}\n#amt .gpActions [data-action=groupMore] svg{stroke-width:3}\n#amt .gpActions [data-action=threadSearch] svg{stroke-width:2.4}\n#amt .gpTabs{\n position:sticky;top:calc(var(--gp-top) + 14px);z-index:1;isolation:isolate;\n width:min(100%,var(--count)*106px);padding:3px;height:40px;margin:auto auto 13px;border-radius:28px;touch-action:pan-y;\n user-select:none;-webkit-user-select:none;-webkit-touch-callout:none;overflow:clip\n}\n#amt .gpTabs .tabItems{grid-template-columns:repeat(var(--count),minmax(0,1fr))}\n#amt .gpTabs .tabLens{inset:3px auto 3px 3px;width:calc((100% - 6px)/var(--count))}\n#amt .gpTabs button{color:#d8dce2;font-size:14px;font-weight:500;border-radius:22px;touch-action:pan-y}\n#amt .gpTabs button:active{transform:none;opacity:1}\n#amt .gpTabs:not(.isLifting) [aria-selected=true],#amt .gpTabs .isTarget{color:#fff}\n#amt .gpList{border-radius:21px;background:var(--gp-card);overflow:hidden}\n#amt .gpBody h3{margin:20px 14px 8px;font-size:14px;color:#b1bac8;font-weight:520}\n#amt .gpBody .member,#amt .gpResource{position:relative;padding-inline:16px;gap:7px}\n#amt .gpBody .member+.member:after,#amt .gpResource+.gpResource:after{content:'';position:absolute;inset:0 0 auto 68px;height:1px;background:var(--gp-line)}\n#amt .gpMember,#amt .gpResource button{display:flex;align-items:center;justify-content:flex-start;text-align:left;gap:12px;flex:1;min-height:59px}\n#amt .gpList .col{gap:1px;line-height:1.3}\n#amt .gpList b{font-size:15px;font-weight:525;letter-spacing:-.21px}\n#amt .gpList small{font-size:13px;font-weight:400;color:#a6afbe;letter-spacing:-.08px}\n#amt .gpOnline{color:var(--gp-blue)}\n#amt .gpOwner{padding:2px 8px;border-radius:14px;background:#a487f324;color:#c1acff;font-size:12px;letter-spacing:0}\n#amt .gpRemove{color:#99a3b2;margin-right:-10px}\n#amt .gpRemove:hover{color:#ff858a}\n#amt .gpResource{padding-block:12px}\n#amt .gpResource button{width:100%;min-height:40px}\n#amt .gpResource button>svg{color:#a7aebd}\n#amt .gpLetter{display:grid;place-items:center;background:#10141ca6;color:#b5c3d6;width:40px;height:40px;border-radius:10px;font-weight:580;font-size:18px}\n#amt .gpResource a{margin-left:52px;color:var(--gp-blue);font-size:14px;line-height:1.6;text-decoration:none}\n#amt .gpResource a:hover{text-decoration:underline}\n#amt .gpStatus{text-align:center;margin:26px auto;color:#a7afbc;font-size:14px}\n#amt .gpRetry{margin:auto;color:var(--gp-blue);min-height:44px}\n#amt .gpMenu{\n position:absolute;z-index:3;overflow:auto;overscroll-behavior:contain;max-height:calc(100% - 24px);border-radius:var(--menu-radius);\n width:min(244px,100% - 24px);padding:6px\n}\n#amt .gpMenu button{border-radius:15px;min-height:44px;justify-content:flex-start;text-align:left;width:100%;gap:11px;padding-inline:12px;font-size:15.5px;font-weight:var(--label-weight)}\n#amt .gpMenu .gpDanger{color:#ff747a;position:relative;margin-top:7px}\n#amt .gpDanger:before{content:'';position:absolute;inset:-4px 11px auto;height:1px;background:#ffffff21}\n#amt .gpEditor{z-index:4}\n#amt .gpForm{width:min(520px,100%);margin:auto;padding:calc(var(--gp-top) + 13px) 15px calc(var(--gp-bottom) + 18px);display:flex;flex-direction:column}\n#amt .gpBar{display:grid;grid-template-columns:44px 1fr 44px;align-items:center;padding-bottom:22px;text-align:center;gap:4px}\n#amt .gpBar h2{font-size:18px;letter-spacing:-.42px;font-weight:610}\n#amt .gpForm :is(.find,.field){width:100%;min-height:46px;margin:0 0 10px;background:var(--gp-card)}\n#amt .gpForm textarea.field{height:148px;flex-shrink:1;resize:none;padding:13px 15px;border-radius:18px}\n#amt .gpForm p{padding:3px 8px 8px;color:#b0b7c3;font-size:14px}\n#amt .gpForm .people{max-height:100%;background:var(--gp-card);border-radius:21px;padding-inline:6px}\n#amt .gpForm .pickerFoot{margin-top:auto}\n#amt .gpForm .chosen,#amt .gpForm .primary{background:#4b88f2;color:#fff}\n#amt .gpForm .primary{margin-top:8px;font-weight:580}\n#amt .gpForm .person strong{font-weight:530}\n#amt .gpPictureArea{position:relative;width:fit-content;margin-inline:auto}\n#amt .gpPhotoControls{position:absolute;inset:0}\n#amt .gpEditing .gpEditAction button{color:var(--gp-blue)}\n#amt .gpEditGroup{width:min(590px,100%);margin:18px auto 0}\n#amt .gpCamera{grid-area:1/1}\n#amt .gpPortrait .ava{color:transparent}\n#amt .gpCamera{\n position:relative;display:grid;place-items:center;width:100%;height:100%;\n background:#0006;color:white;border-radius:50%;box-shadow:inset 0 0 0 .65px #fff3\n}\n#amt .gpCamera svg{stroke-width:1.55;filter:drop-shadow(0 1px 3px #0005)}\n#amt .gpClearPhoto{position:absolute;right:-19px;bottom:-4px;color:var(--red)}\n#amt .gpPhotoStatus{text-align:center;color:var(--muted);font-size:14px;margin:-6px 6px 14px;overflow-wrap:anywhere}\n#amt .gpNameField{\n display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:3px 8px;\n padding:12px 16px;background:var(--surface);border-radius:21px;cursor:text\n}\n#amt .gpNameField>span{grid-column:1/-1;color:var(--muted);font-size:13px;font-weight:450}\n#amt .gpNameField:focus-within>span{color:var(--gp-blue)}\n#amt .gpNameField .gname{height:26px;font-size:16px;outline:none}\n#amt .gpNameField small{font-size:13px;font-variant-numeric:tabular-nums;color:var(--muted)}\n#amt .gpEditGroup p{padding:9px 16px;color:var(--muted);font-size:13px}\n@container groupPage (max-width:560px){\n #amt .gpBase:has(.gpEditAction button) .gpTabs{position:relative;top:0}\n}\n@container groupPage (max-width:365px){\n #amt .groupProfile .gpTextButton{padding-inline:10px;font-size:15px}\n #amt .gpPhotoControls .gpClearPhoto{right:-10px}\n}\n@container groupPage (max-width:312px){\n #amt .gpBase:has(.gpEditAction button) .gpWrap{padding-top:calc(var(--gp-top) + 65px)}\n}\n\n@media (hover:hover){\n #amt .gpMenu button:hover,#amt .gpForm .person:hover,#amt .gpActions button:hover span{background-color:#ffffff18}\n #amt .gpBody .member:has(button:hover),#amt .gpResource:has(button:hover){background:#ffffff06}\n}\n@container groupPage (max-width:460px){\n #amt .gpTabs{position:relative;top:0}\n #amt .gpBody .member,#amt .gpResource{padding-inline:12px}\n #amt .gpBody .member+.member:after,#amt .gpResource+.gpResource:after{left:64px}\n #amt .gpList b{font-size:16px}\n}\n@container groupPage (max-width:365px){\n #amt .gpMember small:has(.gpSeen) .gpRole{display:none}\n}\n@container groupPage (max-height:495px){\n #amt .gpWrap{padding-top:calc(var(--gp-top) + 10px)}\n #amt .gpPhoto .ava{--av:64px!important}\n #amt .gpWrap .gpName{margin-top:6px;font-size:18px}\n #amt .gpActions{margin:10px auto}\n #amt .gpActions span{width:44px;height:44px}\n #amt .gpActions button{gap:3px}\n #amt .gpForm textarea.field{height:86px}\n}\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt .groupProfile .gpGlass{background:#323844;backdrop-filter:none;-webkit-backdrop-filter:none}\n}\n\n#amt [data-wallpaper^=default]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M11,29l26-19,0,25-12-4-3,7-2-8-9-1M20,30l17-20-12,21M79,35q-1-11,10-9,9,2,7,11-3,11-12,6-5-2-5-8M84,32l-1,1M91,34l0,1M83,37q3,5,7,2M130,29l3-14,17-1-3,16M132,20l17-1M130,29c-2,7-13,4-7-1q3-2,7,1M147,30c-2,7-13,5-8,0q4-2,8,0M191,20l4,4,6-2-3,5,3,5-6-1-3,5-1-6-5-2,5-2ZM244,34c-18-21,0-28,5-16,11-7,21,9-5,16ZM42,66l-1-5,5,4q2,1,5,3l6,0-4,3q1,14-11,9-12-7,0-14M42,71l0,0M49,74l-1,1M42,75l1,2,2-1M39,72l-4-2M49,77l5,2M101,102q-6,0-8-7-4-11,10-15,14-4,18,7,3,12-12,14l-8,8,0-7M101,93l0,1M107,91l0,1M113,89l0,1M157,55l-2,11,4-2,2,8,4-14-5,2,0-6ZM192,87l33-14-6,28-12-8-5,7-1-9-9-4M201,91l24-18-18,20M253,70l4-4,7,0,4,5-9,10ZM253,70l15,1M258,70l1,11,4-10M27,118l1,11,10,3-10,5,1,11-8-9-11,4,6-10-6-9,10,3ZM78,150c-19-3-13-15-5-11,2-9,16-6,5,11ZM133,116l-2-7,6,5q4,0,8,2l8-1-4,4q5,18-12,15-18-5-4-18M135,122l-1,1M144,124l0,1M136,127l2,3,2-2M131,125l-6-2M146,128l6,1M184,137q2-9,10-4,8,5,3,11-6,8-13,2-3-4,0-9M188,136l0,2M194,140l-1,1M186,140q1,5,5,4M242,159q-6,0-8-6-2-10,10-14,12-3,15,7,3,10-11,12l-6,7,0-6M241,151l1,1M247,149l0,1M252,148l0,0M47,181l-8,10,6,1-3,9,12-12-7-1,3-7ZM94,198l6-12,16,3-7,15M98,190l16,4M94,198c-4,7-14,1-7-2q4-1,7,2M109,204c-3,6-13,1-7-2q4-2,7,2M160,161l6,10,10-1-7,8,4,11-10-5-9,7,2-11-10-6,11-2ZM204,205l3-6,6-1,5,3-4,11ZM204,205l14-4M209,204l5,8,0-10M255,195q0-11,10-8,10,3,7,11-4,11-13,6-5-3-4-9M260,193l0,1M267,195l0,1M259,198q2,4,7,2M17,238l-1-6,6,5q4,0,7,2l8,0-5,5q4,18-14,13-16-7-1-19M18,245l0,0M27,248l-1,1M19,250l1,2,2-1M14,247l-6-3M28,252l7,2M60,245l29-17-2,27-12-6-4,7-2-8-9-3M69,248l20-20-14,21M131,252c-9-12,1-15,3-8,7-4,12,6-3,8ZM179,248q-5-3-3-10,3-10,15-6,13,4,10,14-3,11-16,5l-10,2,4-5M183,240l0,1M188,242l0,1M194,244l-1,1M235,255l-2-13,15-7,3,16M234,247l15-7M235,255c1,8-11,9-7,2q2-3,7-2M251,251c0,7-10,9-7,3q2-4,7-3M57,5q1,4,5,5-4,1-5,5-1-4-4-5,3-1,4-5ZM126,60q1,0,0-2,0-1-2,0-1,0,0,2,0,1,2,0ZM180,12l-6-4M179,7l-4,6M266,117l-2-3-2,2M14,90l0-1M15,86l1-2M71,89q5,3,8-1-2,5,2,9-5-3-8,1,2-5-2-9ZM174,101q1-1-1-1-1-1-1,1-1,1,1,1,1,1,1-1ZM47,154l-6,2M43,152l2,6M116,157l-4,0,1,4M219,131l-1-1M216,127l0,0M18,214q5-3,4-7,3,4,8,3-5,3-4,7-3-4-8-3ZM80,178q-1-2-2,0-2,1,0,2,1,2,2,0,2-1,0-2ZM137,201l-2,6M133,203l6,2M179,210l-2,3,3,2M232,181l-1,0M227,181l-1,0M267,237q0-4-3-6,3,0,5-4,0,4,3,6-3,0-5,4ZM102,265q-2,1-2,2,1,2,2,2,2-1,2-2-1-2-2-2ZM212,263l6,6M212,269l6-6%22/%3E%3C/svg%3E')}\n#amt [data-wallpaper^=midnight]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M27,26l-4-13,2,5-5-1,5,1,3-4M27,26l9-10-3,4-1-5,1,5,5,1M27,26l14,3-6-1,4-4-4,4,2,4M27,26l4,13-2-5,5,1-5-1-3,4M27,26l-9,10,3-4,1,5-1-5-5-1M27,26l-14-3,6,1-4,4,4-4-2-4M89,26q0,8,7,11-8,0-11,7,0-8-7-11,8,0,11-7ZM140,21l-3-5,4-6,2,7-3,4M142,24l4-5,7,0-5,5-6,0M142,27l5,1,4,6-7-1-2-6M138,29l3,5-4,6-2-7,3-4M136,26l-4,5-7,0,5-5,6,0M136,23l-5-1-3-7,6,2,2,6M194,27l-3-7,2,4,2-3-1,4M194,27l7-3-4,2,3,2-4-1M194,27l3,7-2-4-2,3,1-4M194,27l-7,3,4-2-3-2,4,1M251,11l0,9,10-2-8,6,7,4-8,0,2,9-6-7-5,7,0-9-10,2,8-6-7-4,8,0-2-9,6,7ZM50,63l1,5-4,1-1-4,4-2-8,15,2,4-2-4-3,2M51,82l-4-2,0-3,4,1,0,4-9-14-4-1,4,1,1-3M34,74l3-3,4,2-3,3-4-2,17-1,2-3-2,3,3,2M102,77l3,9-4,5,4-5,6,1M118,80l-7,7-6-1,6,1,2,6M122,95l-9-2-2-6,2,6-4,5M112,107l-3-9,4-5-4,5-6-1M96,104l7-7,6,1-6-1-2-6M91,88l10,3,2,6-2-6,4-5M109,91q-1-2-3-1-2,1-1,3,1,2,3,1,2-1,1-3ZM160,63l-3-7M160,63l4-6M160,63l7,1M160,63l3,7M160,63l-4,6M160,63l-7-1M210,88l-1-16,0,7-4-3,4,3,5-4M210,88l13-9-5,4,0-6,0,6,5,2M210,88l14,7-6-3,6-3-6,3,2,5M210,88l1,16,0-7,4,3-4-3-5,4M210,88l-13,9,5-4,0,6,0-6-5-2M210,88l-14-7,6,3-6,3,6-3-2-5M261,65l-1,4,5,3M268,70l-3,2,0,5M267,79l-2-2-5,2M259,83l1-4-5-3M252,78l3-2,0-5M253,69l2,2,5-2M260,69q1,4,4,5-3,1-4,5-1-4-4-5,3-1,4-5ZM23,132l4-14-3,9,8-4-6,7M23,132l14,4-9-3,4,8-7-6M23,132l-4,14,3-9-8,4,6-7M23,132l-14-4,9,3-4-8,7,6M71,134l4,5,4-6-1,7,6-1-4,3,5,4-7-1,1,7-4-5-4,6,1-7-6,1,4-3-5-4,7,1ZM142,110l3,6-5,2-3-4,5-4-5,21,3,5-3-5-4,3M150,133l-6,0-1-5,6,0,1,5-17-14-4,0,4,0,1-5M125,129l3-5,6,2-3,4-6-1,21-7,2-5-2,5,5,2M194,133q-2,7,3,11-7-2-11,3,2-7-3-11,7,2,11-3ZM243,137l2,8-3,4,3-4,6,1M256,140l-5,6-6-1,6,1,1,5M260,153l-8-2-1-5,1,5-3,4M251,163l-2-8,3-4-3,4-6-1M238,160l5-6,6,1-6-1-1-5M233,146l9,3,1,5-1-5,3-4M249,149q-1-1-3-1-1,1-1,3,1,1,3,1,1-1,1-3ZM46,191l0-8M46,191l7-4M46,191l7,4M46,191l0,8M46,191l-7,4M46,191l-7-4M105,194l-1-6,5-4,0,6-4,4M106,196l5-3,6,2-5,4-6-3M105,200l5,2,2,6-6-3-1-5M101,200l1,6-5,4,0-6,4-4M100,198l-5,3-6-2,5-4,6,3M101,194l-5-2-1-7,5,4,1,5M162,176l-2-15,1,10,6-7-3,9M162,176l15-2-10,1,7,6-9-3M162,176l2,15-1-10-6,7,3-9M162,176l-15,2,10-1-7-6,9,3M210,198l1,3,5,1M218,200l-2,2,1,5M220,208l-3-1-4,4M214,214l-1-3-5-1M206,212l2-2-1-5M204,203l3,2,4-4M211,202q1,3,5,3-3,1-3,5-1-3-5-3,3-1,3-5ZM265,187q0,8,7,11-8,0-11,7,0-8-7-11,8,0,11-7ZM27,234l2,5-5,3-2-5,5-3-8,20,3,5-3-5-4,2M31,257l-5-1-1-5,6,1,0,5-14-16-5-1,5,1,1-5M8,250l4-5,5,3-4,4-5-2,21-4,3-4-3,4,5,2M77,244l-3-15,1,7-5-3,5,3,4-4M77,244l11-10-4,4,0-5,0,5,5,1M77,244l14,5-6-2,5-3-5,3,2,5M77,244l3,15-1-7,5,3-5-3-4,4M77,244l-11,10,4-4,0,5,0-5-5-1M77,244l-14-5,6,2-5,3,5-3-2-5M136,240l0,5,5-1-4,3,3,3-4-1,1,5-3-4-4,4,0-5-5,1,4-3-3-3,4,1-1-5,3,4ZM192,229l-2,9-6,1,6-1,3,4M202,239l-9,3-3-4,3,4-1,5M198,253l-6-6,1-5-1,5-6,1M184,257l2-9,6-1-6,1-3-4M174,247l9-3,3,4-3-4,1-5M178,232l6,7-1,5,1-5,6-1M190,244q0-2-1-3-2,0-3,1,0,2,1,3,2,0,3-1ZM241,245l-3-4,2-6,3,5-2,5M244,247l2-6,7-2-3,7-6,1M245,250l6-1,4,4-6,2-4-5M243,253l3,4-2,6-3-5,2-5M240,251l-2,6-7,2,3-7,6-1M239,248l-6,1-4-5,6-1,4,5M57,5q1,4,5,5-4,1-5,5-1-4-4-5,3-1,4-5ZM126,60q1,0,0-2,0-1-2,0-1,0,0,2,0,1,2,0ZM180,12l-6-4M179,7l-4,6M266,117l-2-3-2,2M14,90l0-1M15,86l1-2M71,89q5,3,8-1-2,5,2,9-5-3-8,1,2-5-2-9ZM174,101q1-1-1-1-1-1-1,1-1,1,1,1,1,1,1-1ZM47,154l-6,2M43,152l2,6M116,157l-4,0,1,4M219,131l-1-1M216,127l0,0M18,214q5-3,4-7,3,4,8,3-5,3-4,7-3-4-8-3ZM80,178q-1-2-2,0-2,1,0,2,1,2,2,0,2-1,0-2ZM137,201l-2,6M133,203l6,2M179,210l-2,3,3,2M232,181l-1,0M227,181l-1,0M267,237q0-4-3-6,3,0,5-4,0,4,3,6-3,0-5,4ZM102,265q-2,1-2,2,1,2,2,2,2-1,2-2-1-2-2-2ZM212,263l6,6M212,269l6-6%22/%3E%3C/svg%3E')}\n#amt [data-wallpaper^=forest]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M15,30q5-28,24-8,1,4-6,5l3,8q-5,4-12,3l-1-8q-8,4-8,0ZM23,30l10-3M25,20l1,1M20,25l1,1M32,21l0,1M81,30q3-3,8-1,5-1,6,4,2,5-10,12-9-12-4-15ZM88,28l1-3M85,33l0,1M89,36l0,1M137,39l2-16M138,31q-12-5-9-10M139,23q-11-4-6-13l5,5,3-4,3,5,6-3q1,11-11,10M193,30q-6-1-8-6,7-2,10,6-1-10,5-10,0,6-5,10l1,5M237,21q9-5,14-10,1,7,6,16l-4-1,4,12-26-9,10-7ZM244,34l-2,4M46,70c1-12,12-5,4,1,10,1,4,12-2,5,1,12-10,7-5,0-9,7-11-5-2-3-11-6,2-13,5-3ZM46,74q1-2,0-2-2-1-2,0-1,2,0,2,2,1,2,0ZM106,90q-12-11-17-3,2,9,10,7-4,16,5,10,4-2,4-10,13,14,14,1l-6-6q7-9,1-13-8,1-11,14M105,87l4,10M158,70q-10-5,5-18,8,14-5,18l-2,5M158,70l4-12M159,65l-3-3M160,62l4-1M195,89q13-29,30-2-1,5-9,4l2,9q-7,4-14,1l1-9q-10,2-10-3ZM205,92l11-1M210,81l0,1M203,85l0,1M216,84l1,1M259,84q-2-10,3-19M259,82q-8-3-7-7,6,0,7,7M259,77q8,0,9-6-6,0-9,6M260,72q-7-3-5-7,4,2,5,7M18,136q-7-8-6-18,14,4,10,19,8-16,17-9-6,10-17,9l-5,9M68,146q3-7,3-12,4,4,11,6l-3,1,8,4-18,9,2-9ZM78,150l2,3M140,120c-2-16,13-10,5,0,13-2,8,14-2,7,5,16-10,12-5,2-11,12-16-4-4-4-16-5-2-17,6-5ZM141,124q0-1-2-2-1,0-2,2,0,1,2,2,1,0,2-2ZM187,134q3-2,7,1,4,1,3,6,1,5-12,6-3-12,2-13ZM193,135l2-3M189,138l0,0M191,142l0,0M246,148q-10-9-15-3,2,8,9,7-4,14,4,8,4-2,4-8,11,12,12,1l-5-5q6-8,1-12-7,1-10,12M246,146l2,8M40,197q-7-10,15-15,0,18-15,15l-3,4M40,197l10-11M44,193l-1-5M47,190l4,1M98,209l6-14M101,202q-10-7-7-11M104,195q-10-6-3-13l3,5,4-2,2,5,6-2q-1,11-12,7M158,182q-9-5-12-15,15-2,17,14,2-18,13-15-2,12-13,15l-1,10M214,215q-4-8-4-18M214,213q-8,1-9-4,5-1,9,4M212,209q7-2,6-8-5,2-6,8M211,204q-7,0-7-4,5,0,7,4M258,191q3-3,8-1,4,0,5,4,2,6-11,11-8-12-2-14ZM265,190l1-4M261,194l0,1M265,197l0,1M23,243c0-16,15-8,5,1,13-1,7,15-2,6,3,17-12,11-6,1-11,11-15-5-3-4-15-6,0-17,6-4ZM24,248q0-2-1-3-2,0-3,1,0,2,1,3,2,0,3-1ZM63,247q9-30,28-6,0,5-8,5l3,8q-6,5-13,3l-1-9q-9,3-9-1ZM72,248l11-2M76,238l0,1M70,242l0,1M83,240l0,1M127,245q6-2,9-5,0,4,3,9l-3-1,2,7-14-6,6-3ZM131,252l-1,3M189,241q-4-14-12-11-3,8,4,11-11,9-1,9,4,1,7-5,3,17,11,8l-2-8q10-2,8-9-7-3-15,5M189,238l-2,10M244,262l-2-15M243,255q-13-1-12-6M242,247q-12,0-10-10l6,3,2-4,4,3,4-5q5,10-6,13M55,9l2,2,2-2M125,58l0,1M124,62l0,2M183,14q-6-3-9,1,2-5-3-9,6,3,9-1-2,5,3,9ZM263,115q-1,1,1,1,1,1,1-1,1-1-1-1-1-1-1,1ZM11,90l6-2M15,92l-2-6M73,94l4,0-1-4M172,100l1,1M175,103l1,1M49,153q-4,2-3,7-2-4-7-3,4-2,3-7,2,4,7,3ZM112,159q1,2,2,0,2-1,0-2-1-2-2,0-2,1,0,2ZM218,133l0-6M221,130l-6,0M23,215l2-3-3-2M78,179l1,0M83,179l1,0M137,199q0,4,3,6-3,0-5,4,0-4-3-6,3,0,5-4ZM178,215q2-1,2-2-1-2-2-2-2,1-2,2,1,2,2,2ZM234,184l-6-6M234,178l-6,6M270,234l-2-3-3,2M101,268l1-1M104,264l0-1M210,261q5,4,9,1-3,4,1,9-5-4-9-1,3-4-1-9Z%22/%3E%3C/svg%3E')}\n#amt [data-wallpaper^=lagoon]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M14,36c10-4,2-20,19-19q6,0,7,4c-7-2-9,9,1,6M15,38q7,2,10-5,7,4,11-4,5,3,8-1M77,31q6-4,10,2,5,5,11,2M76,36q6-4,10,2,5,5,11,2M124,27l29,4-7,7-17-3ZM136,29l3-19-13,13,11,2M142,16l9,11-10-2ZM187,29q-2-6,5-9,6-2,9,5,2,6-5,9-6,2-9-5ZM190,28q-1-3,3-5,3-1,5,3,1,3-3,5-3,1-5-3ZM249,16l-6,20M243,17l11,4M235,21q-3,11,8,15,12,3,15-7M235,21l3,5M258,29l-5,2M249,16c-5-1-2-8,3-6,4,1,3,8-3,6ZM37,69q16-12,16,8-7,0-16-8M40,71q-2,7-6,5M44,74q2,6-4,7M50,77q-3,2-1,6M111,106c-11-2-20-4-18-13q-3-6,4-8,5-9,13-4,7-3,9,4,8,7-8,21ZM110,103l-13-18M110,103l0-22M110,103l-6-21M162,71q-10-3-9-13,2,4,7,4-5-3,0-9-1,6,5,8,3,3-3,10M162,71l0-7M194,96c11-2,6-22,24-16q7,1,8,6c-7-4-12,7-1,7M194,98q7,4,12-3,7,6,13-1,5,4,9,1M251,72q2-7,10-4,5,1,6,5l4-4-1,11-3-4q-10,9-16-4ZM257,68q3,5-1,10M254,72l0,1M10,128q3-13,17-9,13,3,9,17-3,13-17,9-13-3-9-17ZM16,130q2-7,9-5,7,2,5,9-2,7-9,5-7-2-5-9ZM73,138l6,13M70,142l7-4M67,147q4,7,12,4,7-4,4-11M67,147l4,2M83,140l-1,4M73,138c-4,2-6-3-3-5,4-1,6,3,3,5ZM128,121q16-20,22,6-8,2-22-6M131,123q0,9-5,8M139,126q3,6-5,10M146,128q-3,4,1,8M183,133q6-1,8,5,2,6,8,5M181,137q6-1,8,5,1,6,7,5M251,162c-11-2-18-3-16-11q-3-5,4-7,4-8,11-3,6-3,8,3,6,7-7,18ZM250,160l-11-16M250,160l0-19M250,160l-6-19M44,200q-8-8-3-17,0,5,6,7-4-5,4-9-3,5,1,10,1,4-8,9M44,200l3-7M88,195l26,11-8,5-15-7ZM100,200l7-17-15,9,9,4M109,189l4,13-8-4ZM148,178q-2-14,12-16,14-2,16,12,2,14-12,16-14,2-16-12ZM154,177q0-8,7-9,8,0,9,7,0,8-7,9-8,0-9-7ZM203,208q0-7,8-8,5,0,7,2l2-3,2,9-3-2q-6,10-16,2ZM207,201q5,4,3,10M206,206l0,1M254,191q6-3,10,3,3,6,10,3M252,196q6-3,10,3,4,6,10,3M11,243q19-18,22,8-9,2-22-8M15,245q-2,9-7,7M21,249q3,7-5,9M28,251q-3,4,1,8M62,253c11-3,4-21,22-18q7,1,8,5c-8-3-11,9,0,7M63,256q7,3,11-5,8,5,13-2,5,3,8-1M135,243l-5,11M131,243l6,3M127,245q-3,6,3,9,7,2,9-4M127,245l1,3M139,250l-3,1M135,243c-3-1-1-5,1-4,3,1,2,5-1,4ZM184,256c-8-8-13-13-7-19q1-6,7-4,8-5,12,3,7,2,5,8,2,9-17,12ZM185,253l-1-20M185,253l11-17M185,253l6-19M229,255l28-5-5,9-16,3ZM241,253l-3-18-8,16,10-2M242,239l11,8-9,2ZM59,10q0-1-2-1-1,0-1,1,0,2,1,2,2,0,2-2ZM128,57l-6,4M123,56l4,6M180,9l-4,0,1,4M265,116l-1-1M262,113l-1-1M9,92q4-3,3-8,2,4,7,2-4,3-3,8-2-4-7-2ZM77,91q-1-1-3,1-1,1,1,3,1,1,3-1,1-1-1-3ZM173,98l0,6M170,101l6,0M45,152l-2,3,4,2M114,158l-1,0M109,158l-1,1M217,135q0-4-3-6,3,0,5-4,0,4,3,6-3,0-5,4ZM23,210q-1,1-1,3,1,1,3,1,1-1,1-3-1-1-3-1ZM76,177l6,4M77,182l4-6M134,202l2,3,3-2M179,212l-1,1M176,216l0,1M236,186q-5-4-9-1,3-4-1-9,5,4,9,1-3,4,1,9ZM267,232q-1,1,1,1,1,1,1-1,1-1-1-1-1-1-1,1ZM99,268l6-2M103,270l-2-6M212,267l4,0,0-4%22/%3E%3C/svg%3E')}\n#amt [data-wallpaper^=dusk]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M18,31q-5-7,2-13,9-6,16,2M20,33q9,8,16-1,3-4,1-11M17,28q-9,15,12,2,18-12,6-12M89,24q-1,10,7,13-8-1-11,9,1-10-7-13,8,1,11-9ZM95,28l-1,4M93,29l3,1M147,13c-21-3-27,22-8,25q8,0,13-6c-15,4-17-15-5-19ZM146,21l-1,6M142,24l6,0M188,29l2-7,6,0,5,5-2,6-7,1ZM188,29l6-1,2-6M194,28l5,5M194,28l-4-6M234,30l7-7q4-11,20-9,0,12-13,16l-7,3,0-10M240,34l-3,2M237,27l-4-3,10-4M250,28l-2,9-4-6M254,20q-4-3-5,1,1,3,5-1ZM38,70q3-8,10-4,8,3,4,10-3,8-10,4-8-3-4-10ZM40,73q2-7,9-4,4,5-3,8-5,0-3-4,1-3,3-1M103,78l7,9,10-3-6,9,6,9-11-3-7,9,0-11-10-5,10-3ZM159,71l2-17M161,71l4-15M155,69l2-14M155,69q4,6,6,2M199,91q-4-9,6-14,11-4,16,7M200,94q9,11,18,2,5-3,4-11M199,88q-14,14,12,4,23-8,10-10M251,70l5-5,9,1,5,6-11,11ZM251,70l19,2M256,65l1,6,2,12,5-11,1-6M257,71l4-5,3,6M11,129l11-9,9,6,3,13-9,8-12-7ZM11,129l11,4,9-7M22,133l3,14M22,133l0-13M72,153l-1-8q-3-7,6-14,7,6,1,14l-2,5-5-5M77,152l-1,3M71,150l-3,0,3-7M79,144l3,5-5,0M76,138q-3-1-2,2,3,1,2-2ZM129,122q2-11,12-8,11,2,8,12-2,11-12,8-11-2-8-12ZM132,125q1-9,10-7,7,4,0,11-7,2-6-5,1-3,4-2M195,132q-4,8,2,12-7-3-12,4,4-8-2-12,7,3,12-4ZM199,137l-2,3M197,137l2,2M243,138l7,7,8-2-5,8,5,8-9-3-7,8,0-10-8-4,8-3ZM41,198l11-16M44,200l10-14M38,195l9-14M38,195q1,8,6,5M113,188c-18-8-31,13-13,21q7,2,13-2c-14,0-12-18,0-19ZM110,195l-2,5M106,196l6,3M149,178l7-13,11,2,8,12-6,10-13-1ZM149,178l12-1,6-10M161,177l8,12M161,177l-5-12M203,206l3-6,8-2,6,3-6,13ZM203,206l17-5M206,200l2,4,6,10,0-11,0-5M208,204l2-5,4,4M266,185q-2,10,6,13-8-1-12,9,2-10-6-13,8,1,12-9ZM271,190l-1,3M269,191l4,1M12,243q4-9,14-6,9,4,6,14-4,9-14,6-9-4-6-14ZM15,247q2-9,11-6,6,6-2,11-7,1-5-5,1-4,5-1M67,248q-5-8,4-14,10-5,16,5M68,251q10,9,18,0,4-4,2-11M66,245q-11,15,13,3,21-11,8-11M126,250l4-4q2-6,11-4,0,7-7,8l-5,2,1-6M129,253l-2,1M127,248l-2-2,6-2M134,249l-1,5-2-3M137,245q-2-2-3,0,1,2,3,0ZM192,230l1,10,9,3-9,4,0,10-7-8-10,3,6-8-6-9,9,3ZM245,236c-19,3-18,28,1,25q7-2,10-10c-12,8-20-8-11-15ZM247,243l1,6M244,247l6-1M59,10q0-1-2-1-1,0-1,1,0,2,1,2,2,0,2-2ZM128,57l-6,4M123,56l4,6M180,9l-4,0,1,4M265,116l-1-1M262,113l-1-1M9,92q4-3,3-8,2,4,7,2-4,3-3,8-2-4-7-2ZM77,91q-1-1-3,1-1,1,1,3,1,1,3-1,1-1-1-3ZM173,98l0,6M170,101l6,0M45,152l-2,3,4,2M114,158l-1,0M109,158l-1,1M217,135q0-4-3-6,3,0,5-4,0,4,3,6-3,0-5,4ZM23,210q-1,1-1,3,1,1,3,1,1-1,1-3-1-1-3-1ZM76,177l6,4M77,182l4-6M134,202l2,3,3-2M179,212l-1,1M176,216l0,1M236,186q-5-4-9-1,3-4-1-9,5,4,9,1-3,4,1,9ZM267,232q-1,1,1,1,1,1,1-1,1-1-1-1-1-1-1,1ZM99,268l6-2M103,270l-2-6M212,267l4,0,0-4%22/%3E%3C/svg%3E')}\n#amt [data-wallpaper^=graphite]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20fill%3D%22none%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%3E%3Cpath%20d%3D%22M14,23l6-2-2-6,10-3,2,6,5-2,5,13-6,2,2,6-10,3-2-6-5,2ZM24,25l5-2,2,5-6,2ZM89,25l8,7-2,10-10,3-8-7,2-10ZM79,28l8,7,10-3M87,35l-2,10M130,32l-5-9,8-8M145,35l8-8-5-9M144,14l-10,22M191,34l1-12,9,9-6-2ZM184,23l3-1M197,18l1,3M196,20l3-1M237,21q3-12,14-8,10,3,6,14-3,12-14,8-10-3-6-14ZM237,21l20,6M251,13q6,14-8,22-6-14,8-22ZM35,73l14-8,2,16ZM35,73l12,6-1-9-7,5M38,78l8,4M93,96l11-13,17,5-11,13ZM95,102l17,5,11-13M106,90l4,1-2,3-4-1ZM153,60l10-4,4,10-10,4ZM157,62l4-2,2,4-4,2ZM155,56l1,3,4-2-1-2M167,58l-3,1,2,4,2-1M165,70l-1-3-4,2,1,2M153,68l3-1-2-4-2,1M197,81l7,0-1-7,12-1,0,7,7-1,1,16-7,0,1,7-12,1,0-7-7,1ZM206,86l7,0,1,5-7,1ZM250,75l6,1,3-8,2,13,4-6,4,1M11,140l15-18,3,23-7-9ZM12,116l6,2M37,121l-2,6M33,123l6,1M68,146q-4-7,3-11,8-3,11,5,4,7-3,11-8,3-11-5ZM68,146l14-6M71,135q11,5,8,16-11-5-8-16ZM127,127l15-15,7,20ZM127,127l16,4-3-11-8,8M131,132l12,3M195,132l4,8-5,8-9,0-4-8,5-8ZM186,132l4,8,9,0M190,140l-5,8M235,154l10-12,14,4-10,12ZM236,159l15,4,10-11M246,148l4,1-2,3-4-1ZM40,185l12,0,0,12-12,0ZM43,188l6,0,0,6-6,0ZM44,182l0,3,4,0,0-3M55,189l-3,0,0,4,3,0M48,200l0-3-4,0,0,3M37,193l3,0,0-4-3,0M93,202l-2-10,9-6M106,208l9-6-2-10M110,188l-14,18M154,188l7-23,12,21-10-6ZM145,165l7-1M171,160l1,6M168,163l6-1M204,210l5-1,0-8,7,11,0-7,5-1M266,186l7,7-3,11-10,2-7-7,3-11ZM256,188l7,8,10-3M263,196l-3,10M9,248l17-12,5,20ZM9,248l16,6-2-11-8,7M13,254l12,4M64,239l6-1-1-7,11-2,1,7,6-2,3,15-6,1,1,7-11,2-1-7-6,2ZM73,242l7-1,1,6-7,1ZM127,245q3-7,9-4,5,2,3,8-3,7-9,4-5-2-3-8ZM127,245l12,4M136,241q3,8-6,12-3-8,6-12ZM175,239l15-4,11,12-15,4ZM174,245l10,12,15-5M189,241l2,3-4,1-2-3ZM236,259l-7-8,4-9M251,256l4-9-7-8M243,237l-2,24M56,9l1,1M59,12l1,1M130,56q-4,3-3,7-2-3-7-1,4-3,3-7,2,3,7,1ZM176,12q2,1,3-1,1-2-1-3-2-1-3,1-1,2,1,3ZM264,118l0-6M267,115l-6,0M14,92l1-3-4-2M75,93l1,0M80,92l1,0M174,96q0,4,3,5-3,1-5,5,0-4-3-5,3-1,5-5ZM45,157q1-1,1-3-1-1-3-1-1,1-1,3,1,1,3,1ZM116,160l-6-4M115,155l-4,6M220,132l-2-3-2,2M23,213l1-1M26,209l0-1M74,175q5,3,9,0-3,4,1,8-5-3-9,0,3-4-1-8ZM137,204q1-1-1-1-1-1-1,1-1,1,1,1,1,1,1-1ZM181,212l-6,2M177,210l2,6M234,180l-4,0,0,4M269,233l-1-1M266,229l0-1M96,268q5-2,5-6,2,4,7,4-5,2-5,6-2-4-7-4ZM216,265q-1-2-2,0-2,1,0,2,1,2,2,0,2-1,0-2Z%22/%3E%3C/svg%3E')}\n#amt [data-wallpaper^=love]{--motif:url('data:image/svg+xml,%3Csvg%20xmlns%3D%22http://www.w3.org/2000/svg%22%20viewBox%3D%220%200%20280%20280%22%20stroke%3D%22black%22%20stroke-width%3D%221.45%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%20fill%3D%22none%22%3E%3Cpath%20transform%3D%22translate%2825%2027%29%20rotate%28-19%29%20scale%281.08%29%22%20stroke-width%3D%221.34%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%2865%2038%29%20rotate%28-8%29%20scale%280.72%29%22%20stroke-width%3D%222.01%22%20d%3D%22M0-8Q1-1%207%200Q1%201%200%208Q-1%201-7%200Q-1-1%200-8Z%22/%3E%3Cpath%20transform%3D%22translate%28106%2022%29%20rotate%2812%29%20scale%280.9%29%22%20stroke-width%3D%221.61%22%20d%3D%22M-14-10H14Q17-10%2017-7V8Q17%2011%2014%2011H-14Q-17%2011-17%208V-7Q-17-10-14-10ZM-16-9L-4-1M16-9L4-1M0%205C-9-1-3-7%200-3C3-7%209-1%200%205Z%22/%3E%3Cpath%20transform%3D%22translate%28165%2040%29%20rotate%2818%29%20scale%280.64%29%22%20stroke-width%3D%222.27%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%28223%2027%29%20rotate%2822%29%20scale%280.95%29%22%20stroke-width%3D%221.53%22%20d%3D%22M-1%201C-11-1-10-11-8-15L-3-10L0-17L4-10L10-14C11-6%207%201-1%201ZM0%201Q-1%2013%203%2019M0%2014Q-9%2013-11%205Q-3%206%200%2014ZM1%2017Q1%209%2010%205Q10%2014%201%2017Z%22/%3E%3Cpath%20transform%3D%22translate%28262%2053%29%20rotate%280%29%20scale%280.92%29%22%20stroke-width%3D%221.58%22%20d%3D%22M0-8Q1-1%207%200Q1%201%200%208Q-1%201-7%200Q-1-1%200-8Z%22/%3E%3Cpath%20transform%3D%22translate%2847%2085%29%20rotate%28-17%29%20scale%280.94%29%22%20stroke-width%3D%221.54%22%20d%3D%22M-3-3Q0-5%203-3V3Q0%205-3%203ZM-3-2C-18-16-18-8-16%203C-15%207-7%203-3%201M3-2C18-16%2018-8%2016%203C15%207%207%203%203%201M-1%204Q-4%2014-13%2014Q-10%2012-11%209M1%204Q4%2014%2013%2014Q10%2012%2011%209%22/%3E%3Cpath%20transform%3D%22translate%2898%2078%29%20rotate%2810%29%20scale%280.78%29%22%20stroke-width%3D%221.86%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%28145%2094%29%20rotate%28-6%29%20scale%280.82%29%22%20stroke-width%3D%221.77%22%20d%3D%22M-8%203Q-7-6%200-15Q3-2%2010%200M0-15Q12-17%2015-8Q4-8%200-15ZM-9%203C-18-1-20%2015-10%2016C-3%2017%202%204-9%203ZM10%200C0%200%201%2014%2011%2014C19%2014%2019%200%2010%200ZM-14%209L-13%207M7%206L8%204%22/%3E%3Cpath%20transform%3D%22translate%28202%2088%29%20rotate%28-15%29%20scale%281.22%29%22%20stroke-width%3D%221.19%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%28255%20112%29%20rotate%28-23%29%20scale%280.73%29%22%20stroke-width%3D%221.99%22%20d%3D%22M-14-10H14Q17-10%2017-7V8Q17%2011%2014%2011H-14Q-17%2011-17%208V-7Q-17-10-14-10ZM-16-9L-4-1M16-9L4-1M0%205C-9-1-3-7%200-3C3-7%209-1%200%205Z%22/%3E%3Cpath%20transform%3D%22translate%2817%20135%29%20rotate%280%29%20scale%280.83%29%22%20stroke-width%3D%221.75%22%20d%3D%22M0-8Q1-1%207%200Q1%201%200%208Q-1%201-7%200Q-1-1%200-8Z%22/%3E%3Cpath%20transform%3D%22translate%2881%20139%29%20rotate%2817%29%20scale%280.92%29%22%20stroke-width%3D%221.58%22%20d%3D%22M-9%2010Q-15%206-15-1A15%2013%200%201%201-3%2012L-11%2015ZM0%205C-15-6-4-11%200-5C4-11%2015-6%200%205Z%22/%3E%3Cpath%20transform%3D%22translate%28138%20146%29%20rotate%28-17%29%20scale%280.72%29%22%20stroke-width%3D%222.01%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%28181%20135%29%20rotate%28-14%29%20scale%280.87%29%22%20stroke-width%3D%221.67%22%20d%3D%22M0-8Q1-1%207%200Q1%201%200%208Q-1%201-7%200Q-1-1%200-8Z%22/%3E%3Cpath%20transform%3D%22translate%28226%20160%29%20rotate%2814%29%20scale%280.91%29%22%20stroke-width%3D%221.59%22%20d%3D%22M-3-3Q0-5%203-3V3Q0%205-3%203ZM-3-2C-18-16-18-8-16%203C-15%207-7%203-3%201M3-2C18-16%2018-8%2016%203C15%207%207%203%203%201M-1%204Q-4%2014-13%2014Q-10%2012-11%209M1%204Q4%2014%2013%2014Q10%2012%2011%209%22/%3E%3Cpath%20transform%3D%22translate%2836%20186%29%20rotate%28-16%29%20scale%281%29%22%20stroke-width%3D%221.45%22%20d%3D%22M-14-10H14Q17-10%2017-7V8Q17%2011%2014%2011H-14Q-17%2011-17%208V-7Q-17-10-14-10ZM-16-9L-4-1M16-9L4-1M0%205C-9-1-3-7%200-3C3-7%209-1%200%205Z%22/%3E%3Cpath%20transform%3D%22translate%2894%20187%29%20rotate%2812%29%20scale%280.8%29%22%20stroke-width%3D%221.81%22%20d%3D%22M0-8Q1-1%207%200Q1%201%200%208Q-1%201-7%200Q-1-1%200-8Z%22/%3E%3Cpath%20transform%3D%22translate%28131%20207%29%20rotate%28-25%29%20scale%280.84%29%22%20stroke-width%3D%221.73%22%20d%3D%22M-1%201C-11-1-10-11-8-15L-3-10L0-17L4-10L10-14C11-6%207%201-1%201ZM0%201Q-1%2013%203%2019M0%2014Q-9%2013-11%205Q-3%206%200%2014ZM1%2017Q1%209%2010%205Q10%2014%201%2017Z%22/%3E%3Cpath%20transform%3D%22translate%28180%20190%29%20rotate%2820%29%20scale%280.96%29%22%20stroke-width%3D%221.51%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%28257%20207%29%20rotate%28-14%29%20scale%280.65%29%22%20stroke-width%3D%222.23%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%2820%20246%29%20rotate%2814%29%20scale%280.91%29%22%20stroke-width%3D%221.59%22%20d%3D%22M-8%203Q-7-6%200-15Q3-2%2010%200M0-15Q12-17%2015-8Q4-8%200-15ZM-9%203C-18-1-20%2015-10%2016C-3%2017%202%204-9%203ZM10%200C0%200%201%2014%2011%2014C19%2014%2019%200%2010%200ZM-14%209L-13%207M7%206L8%204%22/%3E%3Cpath%20transform%3D%22translate%2877%20235%29%20rotate%28-14%29%20scale%281.24%29%22%20stroke-width%3D%221.17%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20transform%3D%22translate%28122%20260%29%20rotate%28-10%29%20scale%280.83%29%22%20stroke-width%3D%221.75%22%20d%3D%22M0-8Q1-1%207%200Q1%201%200%208Q-1%201-7%200Q-1-1%200-8Z%22/%3E%3Cpath%20transform%3D%22translate%28176%20246%29%20rotate%28-12%29%20scale%281%29%22%20stroke-width%3D%221.45%22%20d%3D%22M-9%2010Q-15%206-15-1A15%2013%200%201%201-3%2012L-11%2015ZM0%205C-15-6-4-11%200-5C4-11%2015-6%200%205Z%22/%3E%3Cpath%20transform%3D%22translate%28231%20256%29%20rotate%2822%29%20scale%280.75%29%22%20stroke-width%3D%221.93%22%20d%3D%22M0%2010C-3%207-13%201-12-5Q-11-14-4-11Q-2-10%200-7C4-15%2013-12%2012-5C12%201%204%207%200%2010Z%22/%3E%3Cpath%20d%3D%22M37%209l2-4m4%208%204-2M218%2080l4-2m-5-3%202-3M53%20236l-3-1m6-4-3-4M7%2071h8m-4-4v8m116-29h7m-3-3v6m68%20181h8m-4-4v8M57%20265h5m-2-3v6%22/%3E%3Ccircle%20cx%3D%2213%22%20cy%3D%22104%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%2269%22%20cy%3D%2210%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%2240%22%20cy%3D%22148%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%2270%22%20cy%3D%22210%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22107%22%20cy%3D%22113%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22167%22%20cy%3D%2273%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22211%22%20cy%3D%22130%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22272%22%20cy%3D%2214%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22246%22%20cy%3D%2272%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22255%22%20cy%3D%22176%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22148%22%20cy%3D%22241%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22216%22%20cy%3D%22204%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22109%22%20cy%3D%22167%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22189%22%20cy%3D%2214%22%20r%3D%221.35%22/%3E%3Ccircle%20cx%3D%22266%22%20cy%3D%22246%22%20r%3D%221.35%22/%3E%3C/svg%3E')}\n\n/* Tokens are scoped to one conversation, including in the preview strip. */\n#amt [data-wallpaper]{\n --tStart:#6c60ed;--tEnd:#625de6;--tGlow:#a38bff;--tSky:#151027;--tLight:#e9e5ff;\n --tTint:#859fff;--tInk:#fbfaff;--tBubble:#292736;--tMuted:#bdbacc;\n --tBackground:linear-gradient(145deg,var(--tSky),#080810 80%);\n --outgoing:linear-gradient(165deg,var(--tStart),var(--tEnd) 90%);\n}\n#amt [data-wallpaper^=love]{\n --tStart:#cb486b;--tEnd:#ac356a;--tGlow:#f89fa5;--tTint:#e66ea5;--tSky:#29141e;--tLight:#ffdae2;--tBubble:#36232e;--tMuted:#d1b4c3;\n --tBackground:linear-gradient(145deg,var(--tSky),#130d17 85%)\n}\n#amt [data-wallpaper^=forest]{--tStart:#249856;--tEnd:#287464;--tGlow:#b5ed71;--tTint:#45d699;--tSky:#0e211c;--tLight:#dcf4e3;--tBubble:#1d3129}\n#amt [data-wallpaper^=midnight]{--tStart:#468cf4;--tEnd:#3858cc;--tGlow:#a28bff;--tTint:#6cddff;--tSky:#080c18;--tLight:#dcecfa;--tBubble:#232a38}\n#amt [data-wallpaper^=dusk]{--tStart:#aa41c7;--tEnd:#6846d0;--tGlow:#e579e6;--tTint:#b989ff;--tSky:#1a1025;--tLight:#f5e1f3;--tBubble:#33233b}\n#amt [data-wallpaper^=lagoon]{--tStart:#129692;--tEnd:#216eb3;--tGlow:#54e4ce;--tTint:#55c2e9;--tSky:#051c28;--tLight:#dbf5f4;--tBubble:#15323a}\n#amt [data-wallpaper^=graphite]{--tStart:#5b647f;--tEnd:#45475c;--tGlow:#d4d7e8;--tTint:#afb4d1;--tSky:#18191c;--tLight:#e3e7ed;--tBubble:#2c2d32}\n#amt [data-wallpaper$=\"-day\"]{--tInk:#161a29;--tBubble:#fffffff5;--tMuted:#4d5264;--tBackground:linear-gradient(143deg,#f9f8ff,var(--tLight));--tTint:var(--tEnd);--tGlow:var(--tStart)}\n#amt :is(.themeCard,.room)[data-wallpaper]{background:var(--tBackground);color:var(--tInk)}\n#amt [data-wallpaper]>.paper{\n display:block;opacity:.245;filter:none;background:linear-gradient(128deg,var(--tGlow),var(--tTint));\n -webkit-mask:var(--motif) center/280px 280px repeat;mask:var(--motif) center/280px 280px repeat\n}\n#amt [data-wallpaper$=\"-day\"]>.paper{opacity:.17}\n#amt [data-wallpaper^=photo]>.paper{background:var(--previewPhoto,var(--privatePhoto,linear-gradient(140deg,#0f1621,#243358))) center/cover no-repeat;opacity:.68;mask:none;-webkit-mask:none}\n#amt .room[data-wallpaper^=photo] footer{background:#090b15a8}\n#amt [data-wallpaper] .bub{background:var(--tBubble);color:var(--tInk)}\n#amt [data-wallpaper] .bub time{color:var(--tMuted)}\n#amt [data-wallpaper] .self .bub{background:var(--outgoing);color:#fff}\n#amt [data-wallpaper] .self .bub time{color:#fffd}\n#amt .room[data-wallpaper] .send{background:var(--outgoing)}\n#amt .room[data-wallpaper$=\"-day\"] footer{background:#ffffffb8}\n#amt .room[data-wallpaper$=\"-day\"] .backCount{background:var(--tInk);color:#fff}\n#amt .room[data-wallpaper$=\"-day\"] :is(header,footer,.pinBar) :is(.glass,.write){color:var(--tInk);background:var(--glass-day);box-shadow:0 1px 5px #25488620,inset 0 0 0 1px #8f97a139}\n#amt .room[data-wallpaper$=\"-day\"] :is(.identity,.blank,header small,.mic,.entry,.plus,.refSource,.refClose,.letters,.bubbleActions,.author,.pinJump,.pinList,.day,.older){color:#293652}\n#amt .room[data-wallpaper$=\"-day\"] .entry::placeholder{color:#656b7a}\n#amt .room[data-wallpaper$=\"-day\"] :is(.compose .write,.compose .write:focus-within,.pinBar){background:#fff;color:#161a29}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) :is(.quote strong,.quote,.transcript,.letters,.rail small){color:#325584}\n#amt .room[data-wallpaper$=\"-day\"] :is(.react,.date,.batch,.batchHead,.attach,.self .letters){color:white}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .react{color:#293652;background:#405c8f19}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .react.mine{background:#405c8f32}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .audioRow .play{color:#fff;background:var(--tEnd)}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .rate{background:#e2edff}\n#amt .themeStage{position:absolute;inset:0;isolation:isolate;z-index:16;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;padding-top:var(--team-top,env(safe-area-inset-top,0px));padding-bottom:var(--team-bottom,env(safe-area-inset-bottom,0px));overflow:hidden}\n#amt .layout main.room.themeVacant{position:absolute;display:flex;inset:0;z-index:10}\n#amt .themeVacant>:not(.paper,.themeStage,.themeBlank){visibility:hidden}\n#amt .themeBlank{position:absolute;top:calc(10px + var(--team-top,env(safe-area-inset-top,0px)));left:16px;right:16px;display:flex;align-items:center;gap:10px}\n#amt .themeBlank small{color:var(--tMuted)}\n#amt .themeEditing>.feed{transform:translateY(calc(-1 * var(--themeLift,0px)));clip-path:inset(var(--themeLift,0px) 0 0)}\n#amt .themeEditing>:is(footer,.toBottom){opacity:0;pointer-events:none}\n@media (prefers-reduced-motion:no-preference){\n #amt .room:has(.themeStage)>.feed{transition:transform .32s cubic-bezier(.18,.84,.21,1),clip-path .32s cubic-bezier(.18,.84,.21,1)}\n #amt .room:has(.themeStage)>footer{transition:opacity .16s}\n #amt .room:has(.themeStage):not(.themeEditing)>.feed{transition-duration:.235s;transition-timing-function:cubic-bezier(.36,.08,.23,1)}\n}\n#amt .themeTray{flex:none;max-height:calc(100% - 14px);padding:14px 0 17px;border-radius:var(--panel-radius);width:min(540px,calc(100% - 14px));margin:0 auto 8px;display:grid;gap:13px;color:white;overflow:auto;overscroll-behavior:contain}\n#amt .themeTopbar{display:grid;grid-template-columns:44px 1fr 44px;align-items:center;text-align:center;padding:0 15px}\n#amt .themeScope{display:block;font-size:12px;line-height:16px;opacity:.76;letter-spacing:-.08px}\n#amt .themeRail{position:relative;display:flex;gap:9px;overflow-x:auto;overscroll-behavior:contain;touch-action:pan-x;scrollbar-width:none;padding:4px 16px;scroll-padding-inline:16px;mask-image:linear-gradient(to right,transparent,#000 14px,#000 calc(100% - 14px),transparent)}\n#amt .themeRail::-webkit-scrollbar{display:none}\n#amt .themeCard{flex:none;display:flex;gap:5px;flex-direction:column;justify-content:flex-start;align-items:stretch;width:clamp(72px,19cqw,84px);height:clamp(85px,13cqh,109px);border-radius:18px;position:relative;overflow:hidden;isolation:isolate;padding:12px 8px 8px;box-shadow:var(--inset-rim)}\n#amt .themeCard .paper{opacity:.38;mask-size:160px;-webkit-mask-size:160px}\n#amt .themeCard i{height:20%;width:79%;border-radius:11px 11px 4px 11px;background:var(--outgoing);align-self:flex-end}\n#amt .themeCard i+i{height:20%;width:68%;border-radius:11px 11px 11px 4px;align-self:flex-start;background:var(--tBubble)}\n#amt .themeCard[aria-pressed=true]{box-shadow:var(--glass-rim),0 0 0 1px var(--glass-fill),0 0 0 3px var(--blue)}\n#amt .themeCard .symbol{font-size:18px;line-height:1.15;display:block;margin:auto auto 0;transition:transform .32s cubic-bezier(.15,.83,.3,1.35)}\n#amt .themeCard[aria-pressed=true] .symbol{transform:translateY(-3px) scale(1.2)}\n#amt .themeCard.photoChoice{align-items:center;justify-content:center;gap:7px;color:#8ab8ff;background:var(--inset-fill)}\n#amt .themeCard.photoChoice small{color:inherit;font-weight:500}\n#amt .themeApply{border-radius:25px;margin:0 16px;min-height:49px;font-weight:500;letter-spacing:-.16px;font-size:16px}\n#amt .themeApply[data-dirty=false]{background:var(--inset-fill);color:#89baff}\n#amt .themeStatus{font-size:12px;color:#ffbfc3;text-align:center;padding:0 12px}\n#amt .themeStage[data-wallpaper$=\"-day\"] .themeTray{color:#191b25;background:var(--glass-day);\n --tool-fill:rgba(255,255,255,.55);--tool-rim:var(--glass-rim),0 1px 5px #25488620;\n --inset-fill:rgba(35,63,105,.085);--inset-rim:inset 0 0 0 1px #25488616\n}\n#amt .themeStage[data-wallpaper$=\"-day\"] .photoChoice{color:#295ba8}\n#amt .themeStage[data-wallpaper$=\"-day\"] .themeApply[data-dirty=false]{background:var(--inset-fill);color:#245ab0}\n@container amteam (max-height:590px){\n #amt .themeTray{border-radius:26px;padding:8px 0 10px;gap:7px}\n #amt .themeCard{height:76px;width:62px;padding:8px}\n #amt .themeApply{min-height:43px;font-size:14px}\n #amt .themeTopbar h2{font-size:16px}\n}\n@media (prefers-reduced-motion:reduce){#amt .themeCard .symbol{transition:none!important}}\n\n@container amteam (max-height:420px){\n #amt .themeTray{padding:5px 0 7px;gap:4px;margin-bottom:5px}\n #amt .themeRail{gap:7px;padding-inline:12px}\n #amt .themeCard{height:60px;width:57px;gap:3px;padding:5px}\n #amt .themeCard[aria-pressed=true] .symbol{transform:translateY(-1px) scale(1.2)}\n #amt .themeTopbar{padding:0 10px}\n #amt .themeApply{min-height:40px;margin-inline:12px}\n}\n\n#amt .room[data-wallpaper] .line:not(.self) .bub.voice{background:var(--tBubble)}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .bub.voice{box-shadow:inset 0 0 0 1px #1625500d}\n#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .letters{background:#e2edff}\n#amt .room[data-wallpaper$=\"-day\"] .identity .who,\n#amt .room[data-wallpaper$=\"-day\"] .identity .onlineText{color:#2c6658}\n#amt .room[data-wallpaper$=\"-day\"] .who .live{color:#165bb3}\n\n\n/* Fixed first baseline for every conversation regardless of preview length. */\n#amt .layout[data-view=chats] .inbox{--avatar:59px;--row-gap:11px;--inbox-type:var(--list-name)}\n#amt .ibhead .editRooms,#amt .ibhead .archiveBack{font-size:16px;font-weight:400;letter-spacing:-.22px;line-height:1.2;padding-inline:14px;font-synthesis:none}\n#amt .inbox>.rows{background:#000}\n#amt .rows .swipeRow:has(>.pinned){background:var(--header);--page:var(--header)}\n#amt .inbox .swipeRow>.chatRow{--face:var(--avatar);height:80px;min-height:0;padding:9px var(--hub-pad);gap:var(--row-gap);color:#fff}\n#amt .swipeRow .chatRow .col{gap:1px;align-self:stretch;justify-content:flex-start;padding:0}\n#amt .swipeRow .chatRow .row{align-items:flex-start;gap:5px}\n#amt .swipeRow .chatRow .row:first-child{min-height:21px;align-items:center}\n#amt .swipeRow .chatRow strong{font-size:var(--inbox-type);font-weight:var(--list-weight);letter-spacing:-.32px;line-height:21px}\n#amt .swipeRow .chatRow :is(time,.prv){color:var(--list-secondary);font-weight:400}\n#amt .swipeRow .chatRow time{font-size:var(--list-time);line-height:20px;letter-spacing:-.18px;font-variant-numeric:normal;gap:3px}\n#amt .swipeRow .chatRow time svg{width:19px;height:19px;color:#5494ff;stroke-width:2.1}\n#amt .swipeRow .chatRow .prv{font-size:calc(var(--inbox-type) - .5px);line-height:20px;letter-spacing:-.24px;flex:1}\n#amt .swipeRow .chatRow .prv>svg{display:inline-block;vertical-align:-2px;margin-right:3px}\n#amt .chatRow .previewAuthor{color:#ededee;font-weight:430}\n#amt .chatRow .rowState{display:flex;align-items:center;justify-content:flex-end;height:37px;padding-top:13px;gap:4px;flex:none}\n#amt .chatRow .count{font-size:13px;font-weight:570;min-width:22px;background:#5088ef}\n#amt .pinnedChat{transform:rotate(0);color:#78787c}\n#amt .rowState .pinnedChat{display:inline-flex;align-items:center}\n/* The same hairline closes the list, including a one-chat folder or archive. */\n#amt .inbox .swipeRow>.chatRow::after{\n display:block;left:calc(var(--avatar) + var(--row-gap) + var(--hub-pad));background:var(--list-rule);\n transform:scaleY(.5);transform-origin:bottom;transition:opacity .15s\n}\n#amt .inbox .swipeRow>.chatRow>.ava.online:after{width:11px;height:11px;background:#40bc86}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .layout[data-view=chats] .inbox{--avatar:50px;--row-gap:10px}\n /* Keep the selected band uninterrupted between rows, retaining the final rule. */\n #amt .inbox .swipeRow>.chatRow.active{--page:#162334;background-color:var(--page)}\n #amt .inbox .swipeRow>.chatRow.active :is(time,.prv){color:#b3bdcd}\n #amt .inbox .swipeRow:not(:last-child)>.chatRow.active:after,\n #amt .inbox .swipeRow:has(+.swipeRow>.chatRow.active)>.chatRow:after{display:none}\n #amt .inbox .swipeRow.sliding>.chatRow{border-radius:calc(26px * var(--swFill))}\n}\n@container amteam (max-width:359px){\n #amt .layout[data-view=chats] .inbox{--avatar:49px;--row-gap:10px}\n #amt .ibhead .editRooms{font-size:15px;padding-inline:11px}\n}\n#amt .swipeRow .chatRow .prv:has(.previewAuthor){display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n\n/* Only the archive has its own back action. */\n#amt .inboxStart{display:flex;min-width:max-content;align-items:center;gap:7px;justify-self:start}\n#amt .inbox.archived:not(.editingRooms) .inboxStart,\n#amt .inbox.archived .exitTeam{display:none}\n#amt .exitTeam svg{margin-left:-2px;stroke-width:2.2}\n#amt .inboxStart:has(.exitTeam) .editRooms{padding-inline:11px}\n@container amteam (max-width:359px) or ((min-width:700px) and (max-width:943px) and (aspect-ratio >= 1/1)){\n #amt .inboxStart{gap:4px}\n #amt .inboxStart:has(.exitTeam) .editRooms{font-size:14px;padding-inline:7px}\n}\n\n/* Selecting chats keeps the header, folder rail and scroll viewport in place. */\n#amt .layout.archiveOpen .hubDock,\n#amt .layout:has(>.inbox>.roomTools.hasSelection) .hubDock,\n#amt .inbox:not(.archived) .archiveMore,\n#amt .inbox.editingRooms :is(.archiveBack,.archiveMore){display:none}\n#amt .inbox .editRooms{position:relative;display:grid;place-items:center;gap:0}\n#amt .inbox .editRooms:before,#amt .inbox .editRooms span{grid-area:1/1}\n#amt .inbox .editRooms:before{content:'Править';visibility:hidden}\n#amt .inbox .editRooms:active{transform:none}\n#amt .inbox.editingRooms .editRooms{display:grid;color:#f6f6f7}\n#amt .inbox .editRooms[data-count]:after{\n content:attr(data-count);position:absolute;right:-3px;top:-3px;\n min-width:19px;height:19px;padding-inline:5px;border-radius:12px;\n background:var(--action);color:white;font-size:12px;font-weight:500;line-height:19px;text-align:center\n}\n#amt .layout .inbox.archived,#amt .inbox.archived .ibhead{background:#000}\n#amt .inbox.archived:not(.editingRooms) .rows{padding-bottom:var(--nav-bottom)}\n#amt .ibhead .archiveMore{justify-self:end}\n\n/* Until the first pick, only the read-all shortcut is needed, beside Compose. */\n#amt .roomTools{position:absolute;z-index:3;display:flex;align-items:center;border-radius:40px}\n#amt .roomTools:not(.hasSelection){top:calc(10px + var(--team-top,env(safe-area-inset-top,0px)));right:calc(var(--hub-pad) + 51px)}\n#amt .archived .roomTools:not(.hasSelection){right:var(--hub-pad)}\n#amt .roomTools:not(.hasSelection) button{width:44px}\n#amt .roomTools:not(.hasSelection) :is(span,button:not([data-action=roomsRead])),\n#amt .roomTools.hasSelection svg{display:none}\n#amt .roomTools.hasSelection{\n bottom:var(--nav-bottom);left:0;right:0;margin-inline:auto;width:min(420px,100% - 30px);\n height:65px;padding:4px;display:grid;grid-template-columns:1.16fr 1fr 1fr\n}\n#amt .roomTools button{\n position:relative;height:100%;min-height:44px;border-radius:inherit;\n font-size:16px;line-height:1.25;font-weight:400;letter-spacing:-.15px;font-synthesis:none;\n color:var(--text);white-space:nowrap;transition:background-color .15s,color .15s\n}\n#amt .roomTools.hasSelection button+button:before{\n content:'';position:absolute;left:0;top:calc(50% - 10px);height:20px;width:1px;background:#ffffff24\n}\n#amt .roomTools button:active{transform:none;opacity:1;background-color:#ffffff12}\n#amt .roomTools [data-action=roomsDelete]{color:var(--red)}\n#amt .roomTools button:disabled{opacity:1;color:#a1a1a7}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .roomTools.hasSelection{width:calc(100% - 24px)}\n}\n@container amteam (max-width:359px) or ((min-width:700px) and (aspect-ratio >= 1/1)){\n #amt .roomTools button{font-size:15px;letter-spacing:normal}\n}\n@container amteam (max-height:510px){\n #amt .roomTools:not(.hasSelection){top:calc(4px + var(--team-top,env(safe-area-inset-top,0px)))}\n}\n@container amteam (max-height:490px){\n #amt .roomTools.hasSelection{bottom:5px;height:56px}\n}\n#amt .roomUndo{position:absolute;left:11px;right:11px;z-index:3;display:flex;align-items:center;justify-content:space-between}\n#amt .roomUndo{bottom:calc(76px + var(--nav-bottom));border-radius:21px;padding:3px 6px 3px 14px;gap:8px;font-size:14px}\n#amt .archived .roomUndo{bottom:calc(9px + var(--nav-bottom))}\n#amt .roomUndo span{flex:1;letter-spacing:-.3px}\n@container amteam (max-height:510px){\n /* Keep search and the first result reachable even while Undo is on screen. */\n #amt .inbox:not(.archived) .roomUndo{bottom:auto;top:calc(7px + var(--team-top,env(safe-area-inset-top,0px)));height:36px;width:94px;margin:auto;padding:0;justify-content:center;background:#28282b;font-size:13px}\n #amt .inbox:not(.archived) .roomUndo svg{display:none}\n #amt .inbox:not(.archived) .roomUndo span{position:absolute;clip-path:inset(50%);pointer-events:none}\n #amt .inbox:not(.archived):has(.roomUndo:not([hidden])) .inboxTitle{visibility:hidden}\n}\n#amt .roomUndo button{color:#74b8ff;padding:0 8px;min-height:42px}\n/* The check occupies the status dot's corner without consuming any row width. */\n#amt .chatRow>.roomCheck{\n position:absolute;z-index:2;pointer-events:none;display:grid;place-items:center;\n left:calc(var(--hub-pad) + var(--avatar) - 19px);top:calc(50% + var(--avatar) / 2 - 19px);\n width:21px;height:21px;border-radius:50%;border:1.5px solid #ffffff96;\n background:#161619b8;box-shadow:0 0 0 2px var(--page)\n}\n#amt .inbox.editingRooms .chatRow>.ava.online:after{visibility:hidden}\n#amt .roomCheck svg{stroke-width:2.6px}\n#amt .inbox.editingRooms .swipeRow>.chatRow[aria-pressed=true]{background-color:#5088ef24}\n#amt .chatRow[aria-pressed=true]>.roomCheck{background:var(--action);color:white;border-color:var(--action)}\n/* Archive sits underneath the top edge until pulled into the list. */\n#amt :is(.rows,.fdAdjacent){--pull:0}\n#amt :is(.rows,.fdAdjacent).hasArchive{--pull:1}\n#amt .archiveSlot{\n display:flex;align-items:stretch;overflow:hidden;height:calc(76px * var(--pull));padding-right:calc(var(--hub-pad) - 8px);\n background:#101012;touch-action:pinch-zoom;opacity:var(--pull);transition:height .25s cubic-bezier(.2,.8,.25,1),opacity .2s\n}\n#amt .rows.pulling .archiveSlot,#amt .fdAdjacent .archiveSlot{transition:none}\n#amt .archiveSlot .archiveLine{width:auto;min-width:0;min-height:0;flex:1;padding:0 0 0 var(--hub-pad);gap:var(--row-gap)}\n#amt .archiveSlot .archiveLine>i{margin:0;width:var(--avatar);height:var(--avatar);flex:none;color:#eee;background:#505055;transform:scale(calc(.72 + var(--pull) * .28))}\n#amt .archiveSlot .archiveLine>.col{flex:1;align-items:flex-start;gap:1px;color:#96969c;font-weight:430}\n#amt .archiveSlot .archiveHide{width:44px;min-height:0;flex:none;color:#a6a6af;touch-action:pinch-zoom}\n#amt .archiveHide svg{stroke-width:2.2}\n#amt :is(.rows,.fdAdjacent):not(.hasArchive,.pulling) .archiveHide{visibility:hidden}\n@media (prefers-reduced-motion:reduce){#amt .archiveSlot{transition:none}}\n#amt .archiveLine strong{font-size:var(--inbox-type);font-weight:620;color:#fff}\n#amt .archiveLine .ell{display:block;max-width:100%}\n#amt .archiveLine>b{background:#67676a;color:#fff;line-height:21px;min-width:21px;border-radius:15px;padding-inline:5px;text-align:center}\n#amt .archiveClip{position:absolute;inset:0 auto 0 0;overflow:hidden;pointer-events:none}\n#amt .layout .archiveClip>.archiveGhost{position:absolute;inset:0;width:100%;height:100%;border:0}\n#amt .folderCard{display:flex;align-items:center;justify-content:flex-start;gap:10px;width:232px;max-width:100%;text-align:left;padding-block:4px;line-height:1.3}\n#amt .folderCard i{display:grid;place-items:center;border-radius:50%;width:40px;height:40px;background:#859fff21;flex:none}\n#amt .folderCard>.col{flex:1;gap:3px}\n#amt .folderCard strong{font-weight:610;font-size:16px;overflow-wrap:anywhere}\n#amt .folderCard .col>span{font-size:14px;letter-spacing:-.2px;font-weight:500}\n#amt .line:not(.self) .folderCard :is(i,.col>span,svg){color:var(--tTint,#83b8ff)}\n#amt .line.self .folderCard i{background:#ffffff27}\n#amt .folderCard>svg{flex:none;opacity:.8}\n\n\n#amt .messageLink{\n color:inherit;text-decoration-line:underline;text-decoration-thickness:1px;\n text-underline-offset:.14em;text-decoration-skip-ink:auto;overflow-wrap:anywhere;word-break:normal\n}\n/* Sharing a grid cell keeps the chat scroller intact behind the results. */\n#amt .room.tsActive{\n --ts-pad:clamp(10px,3cqw,20px);--ts-size:44px;--ts-ink:#f7f7fa;--ts-soft:#abaeb8;\n --ts-surface:#22222ad9;--ts-clear:#aaaab4;--ts-accent:#76b3ff;--ts-wall:#000;--ts-rule:#ffffff20;\n display:grid;grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr) auto\n}\n#amt .room.tsActive[data-wallpaper$=\"-day\"]{\n --ts-ink:#161921;--ts-soft:#5e6572;--ts-surface:#ffffffdf;--ts-clear:#8c929e;\n --ts-accent:#1764c4;--ts-wall:#fff;--ts-rule:#25365824\n}\n#amt .room.tsActive>:is(header,footer,.pinBar,.toBottom){display:none}\n#amt .room.tsActive>.feed,#amt .tsResults{grid-area:2/1;min-height:0}\n#amt .room.tsList{background:var(--ts-wall)}\n#amt .room.tsList>:is(.feed,.paper){visibility:hidden}\n#amt .tsTop,#amt .tsBottom{display:flex;align-items:center;gap:8px;flex-wrap:wrap;position:relative;z-index:2;color:var(--ts-ink);padding-inline:var(--ts-pad)}\n#amt .tsTop{grid-area:1/1;display:grid;grid-template-columns:minmax(0,1fr) auto;padding-block:10px 7px}\n#amt .tsBottom{grid-area:3/1;justify-content:space-between;padding-block:7px 12px}\n#amt :is(.tsTop,.tsBottom) .glass{border-radius:30px}\n#amt .tsActive[data-wallpaper$=\"-day\"] :is(.tsTop,.tsBottom) .glass{background:var(--glass-day);box-shadow:0 1px 6px #152b4624,inset 0 0 0 1px #152b4617}\n#amt .tsField{flex:1;display:flex;align-items:center;gap:8px;height:var(--ts-size);padding:0 6px 0 14px;color:var(--ts-soft)}\n#amt .tsField input{flex:1;width:100%;height:100%;color:var(--ts-ink);font-weight:450;font-size:clamp(16px,4.4cqw,17px);caret-color:var(--ts-accent);outline:none}\n#amt .tsField input::placeholder{color:var(--ts-soft)}\n#amt .tsClear{width:33px;height:100%;flex:none}\n#amt .tsClear svg{width:18px;height:18px;padding:3px;stroke-width:3.1;border-radius:50%;background:var(--ts-clear);color:var(--ts-wall)}\n#amt .tsDay{grid-column:1/-1;justify-self:start;min-height:32px;padding:0 10px 0 12px;font-size:13px;font-weight:600;gap:6px}\n#amt .tsDay svg:first-child{width:16px;height:16px}\n#amt .tsCircle{width:var(--ts-size);height:var(--ts-size);flex:none}\n#amt .tsStats{display:flex;align-items:center;flex:none;max-width:calc(100% - 104px);height:var(--ts-size)}\n#amt .tsCalendar{width:var(--ts-size);height:100%;display:grid;place-items:center;position:relative;flex:none;border-radius:50%;overflow:hidden}\n#amt .tsCalendar.tsFiltered{color:var(--ts-accent)}\n#amt .tsCalendar input{position:absolute;inset:0;width:100%;height:100%;opacity:0}\n#amt .tsCalendar input::-webkit-calendar-picker-indicator{position:absolute;inset:0;width:100%;height:100%;margin:0;padding:0}\n#amt .tsCalendar:has(:focus-visible){outline:2px solid var(--ts-accent);outline-offset:-2px}\n#amt .tsCount{font-size:clamp(12.5px,3.8cqw,15px);font-weight:590;font-variant-numeric:tabular-nums;line-height:1.15;padding-right:15px;overflow-wrap:anywhere}\n#amt .tsToggle{height:var(--ts-size);font-size:15px;font-weight:620;padding-inline:16px}\n#amt .tsNav{position:absolute;bottom:calc(100% + 3px);right:var(--ts-pad);display:grid;gap:8px}\n#amt .tsNav button:disabled{opacity:1;color:var(--ts-soft)}\n#amt .tsNav button:disabled svg{opacity:.55}\n#amt .tsRetry{width:100%;min-height:38px;font-size:13px}\n#amt :is(.tsActive,.gsTarget,.gsResults) .tsMark{background:#ffbf48;color:#251704;border-radius:3px;-webkit-box-decoration-break:clone;box-decoration-break:clone}\n#amt .tsActive .tsCurrent .tsMark{background:#ffdb58;box-shadow:0 0 0 1px #ffb1367a}\n#amt :is(.tsActive,.gsTarget) .tsExtra{display:block;font-size:.95em;line-height:1.4;margin:5px 0 1px;white-space:pre-wrap;overflow-wrap:anywhere}\n#amt :is(.tsActive,.gsTarget) .file .tsMarked{white-space:normal;overflow-wrap:anywhere}\n#amt .tsActive>.feed:has(.tsCurrent){padding-bottom:calc(var(--ts-size) * 2 + 19px)}\n#amt .tsResults{background:var(--ts-wall);color:var(--ts-ink);padding:4px var(--ts-pad) 8px;touch-action:pan-y}\n#amt .tsResults .blank{min-height:85%;color:var(--ts-soft)}\n#amt .tsResults .blank svg{color:var(--ts-soft)}\n#amt .tsHit{display:flex;justify-content:flex-start;align-items:center;width:100%;max-width:720px;margin-inline:auto;gap:12px;text-align:left}\n#amt .tsPreview{display:flex;flex-direction:column;justify-content:center;gap:3px;min-height:74px;padding:10px 0;flex:1}\n#amt .tsHit+.tsHit .tsPreview{border-top:1px solid var(--ts-rule)}\n#amt .tsMeta{display:flex;align-items:baseline;gap:10px;justify-content:space-between;font-size:16px;line-height:1.25}\n#amt .tsMeta b{font-weight:730}\n#amt .tsMeta time{font-size:12px;color:var(--ts-soft);white-space:nowrap;flex:none}\n#amt .tsSnippet{display:-webkit-box;overflow:hidden;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow-wrap:anywhere;font-size:14.5px;line-height:1.36;color:var(--ts-soft)}\n#amt .tsMore{width:100%;min-height:46px;color:var(--ts-accent)}\n@container amteam (max-height:490px){\n #amt .room.tsActive{--ts-size:38px}\n #amt .tsTop,#amt .tsBottom{padding-block:5px;row-gap:4px}\n #amt .tsNav{gap:5px}\n #amt .tsDay{min-height:27px}\n}\n\n/* Search uses the inbox grid. Keep the two actions visually distinct. */\n#amt .inbox .gsTitle{padding:10px var(--hub-pad) 6px;display:flex;align-items:baseline;justify-content:space-between;font-size:15px;font-weight:630;letter-spacing:-.24px;color:#e3e3e8}\n#amt .gsTitle span{font-size:13px;font-weight:400;color:#9e9ea6}\n#amt .gsHit{width:100%;padding-inline:var(--hub-pad);gap:var(--row-gap);text-align:left}\n#amt .gsHit:active{background:#ffffff12;transform:none}\n#amt .gsHit .col{justify-content:center;min-height:77px;gap:3px;padding-block:10px}\n#amt .gsHit+.gsHit .col{box-shadow:inset 0 .5px 0 #ffffff36}\n#amt .gsHit .row{justify-content:start;gap:6px;color:#9999a2}\n#amt .gsHit strong{letter-spacing:-.28px;font-size:calc(var(--inbox-type) - .5px);line-height:20px;font-weight:610;color:#fafafa}\n#amt .gsHit time{font-weight:400;font-size:13px;color:#a6a6af;margin-left:auto}\n#amt .gsHit .gsText{display:-webkit-box;overflow:hidden;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow-wrap:anywhere;line-height:20px;font-size:15px;color:#b1b1b9;letter-spacing:-.2px}\n#amt .gsHit .gsAuthor{color:#e4e4ea;max-width:30%;overflow:hidden;white-space:nowrap;display:inline-block;text-overflow:ellipsis;vertical-align:bottom;margin-right:6px}\n#amt .gsHit .gsAuthor:after{content:':'}\n#amt .gsText svg{display:inline-block;vertical-align:-2px;margin-right:3px}\n#amt .gsStatus,#amt .gsMore{width:100%;font-size:15px;line-height:24px;text-align:center;padding:14px;color:#aaaab1}\n#amt .gsMore{color:#71abff;font-weight:520}\n#amt .gsHit[aria-busy=true]{background:#548df220}\n#amt .gsHit[aria-busy=true] time{font-size:0}\n#amt .gsHit[aria-busy=true] time:before{content:'Открываю…';font-size:13px;color:#91baff}\n#amt .line.gsTarget .bub{box-shadow:0 0 0 1px #ffcf597a}\n#amt .line.gsTarget .tsMark{background:#ffdf72}\n#amt .gsResults .blank{min-height:124px}\n#amt .inbox>.find input[type=search]::-webkit-search-cancel-button{appearance:none;display:none}\n#amt .inbox>.find .clearFind{flex:none;color:#b3b3bb;display:grid;place-items:center;width:40px;height:40px;margin-inline:-9px -12px}\n#amt .inbox>.find .clearFind svg{background:#adadb4;border-radius:50%;color:#323235;stroke-width:3px;padding:3px;width:18px;height:18px}\n#amt .inbox>.find input:not(:placeholder-shown){max-width:calc(100% - 55px)}\n\n/* AMBAR Calls contact page, kept separate from chat profile styles. */\n#amt .callProfile{\n --cpTop:var(--team-top,env(safe-area-inset-top,0px));\n --cpBottom:var(--team-bottom,env(safe-area-inset-bottom,0px));\n --cpEdge:clamp(16px,5.1cqw,26px);\n --cpHead:calc(var(--cpTop) + clamp(58px,9cqh,72px));\n --cpFloor:#0e0e13;\n position:absolute;inset:0;z-index:12;isolation:isolate;\n background:var(--cpFloor);color:#fcf9f7;\n touch-action:pan-y pinch-zoom;overflow-x:hidden;scroll-padding-top:var(--cpHead)\n}\n#amt.dcMini .callProfile{top:var(--dcTop);--cpTop:0px}\n#amt .cpBody{\n display:grid;grid-template-columns:minmax(0,1fr);align-content:start;\n position:relative;max-width:620px;min-height:100%;margin:auto;\n gap:clamp(17px,3cqh,30px);padding-bottom:max(25px,var(--cpBottom))\n}\n#amt .cpHero,#amt .cpTop{grid-area:1/1}\n#amt .cpTop{\n display:flex;align-items:center;gap:8px;align-self:start;\n position:sticky;top:0;z-index:2;height:var(--cpHead);\n padding:var(--cpTop) var(--cpEdge) 0;pointer-events:none;\n background:linear-gradient(to bottom,#09090f57,transparent)\n}\n#amt .cpTop button,#amt .cpBadge,#amt .cpButtons button{\n width:44px;height:44px;pointer-events:auto;border-radius:50%;\n background:#23232d72;color:white;\n box-shadow:inset 0 1px 1px #ffffff42,inset 0 0 0 .65px #fff3,0 3px 6px #0001;\n -webkit-backdrop-filter:blur(16px) saturate(1.4);backdrop-filter:blur(16px) saturate(1.4)\n}\n#amt .callProfile:focus{outline:none}\n#amt .cpTop [data-cp=back]{margin-right:auto}\n#amt [data-cp=back] span,#amt .cpButtons button span{display:none}\n#amt .cpTop [aria-pressed=true]{color:#ffdc91}\n#amt .cpTop [aria-pressed=true] svg,#amt [data-cp=quick][aria-checked=true] svg{fill:currentColor}\n#amt .cpBadge{width:36px;height:36px;display:grid;place-items:center;pointer-events:none;background:#10101588;color:#ead6a9}\n#amt .cpScene{\n position:relative;isolation:isolate;display:flex;align-items:flex-end;gap:12px;\n min-height:clamp(265px,min(103cqw,54cqh),520px);overflow:hidden;\n padding:calc(var(--cpHead) + 32px) var(--cpEdge) 10px\n}\n#amt .cpPortrait{position:absolute;inset:0;z-index:-1;overflow:hidden;container-type:size}\n#amt .cpPortrait .ava{\n width:100%;height:100%;position:absolute;left:0;top:0;\n border-radius:0;box-shadow:none;padding-bottom:10%;\n font-size:clamp(72px,min(26cqw,29cqh),132px);font-weight:510;color:#fff2db\n}\n#amt .cpPortrait .ava[style*=\"background-image\"]{\n width:100cqmax;height:100cqmax;left:50%;translate:-50% 0;padding:0\n}\n#amt .cpPortrait:after{\n content:'';position:absolute;inset:0;\n background:linear-gradient(180deg,#0d0b1014,transparent 30%,#0a0a1012 51%,#0e0e13a8 77%,var(--cpFloor))\n}\n#amt .cpWords{flex:1}\n#amt .cpWords h2{\n margin-bottom:4px;line-height:1.13;font-size:clamp(29px,9.3cqw,42px);\n font-weight:680;letter-spacing:-.04em;overflow-wrap:anywhere;text-wrap:balance;color:#fff;\n text-shadow:0 1px 5px #0004\n}\n#amt .cpWords p{\n display:flex;align-items:center;flex-wrap:wrap;gap:2px 9px;\n font-size:15px;line-height:1.4;color:#e3dee3;letter-spacing:-.25px;overflow-wrap:anywhere\n}\n#amt .cpPresence{display:flex;align-items:center;gap:6px;white-space:nowrap}\n#amt .cpPresence:before{content:'';width:6px;height:6px;background:#a5a2ac;border-radius:50%}\n#amt .cpPresence.cpOnline:before{background:#75e3b2}\n#amt .cpButtons{display:flex;gap:10px;flex:none;margin-bottom:5px}\n#amt .cpButtons button{\n width:clamp(48px,14cqw,62px);height:auto;aspect-ratio:1;\n box-shadow:inset 0 1px 1px #ffffff60,inset 0 0 0 .65px #fff2,0 3px 12px #0001;\n background:linear-gradient(153deg,#45df91,#16bc6c 74%,#26c478)\n}\n#amt .cpButtons [data-cp=video]{background:#ffffff2e}\n#amt .cpButtons svg{width:44%;height:44%;fill:currentColor;stroke-width:1}\n#amt [data-cp=quick]{\n width:calc(100% - var(--cpEdge)*2);min-height:48px;justify-content:flex-start;gap:10px;\n letter-spacing:-.31px;font-size:16px;text-align:left;padding:7px 0;margin:6px var(--cpEdge) 0;color:#e9e9eb\n}\n#amt [data-cp=quick]:active{transform:none}\n#amt [data-cp=quick] svg{color:#f3d396}\n#amt [data-cp=quick] i{margin-left:auto;display:block;flex:none;border-radius:100px;padding:3px;width:47px;background:#484851;transition:background .19s}\n#amt [data-cp=quick] i:before{\n content:'';width:23px;height:23px;display:block;background:white;border-radius:50%;\n box-shadow:0 1px 3px #0003;transition:transform .23s cubic-bezier(.27,.96,.29,1.12)\n}\n#amt [data-cp=quick][aria-checked=true] i{background:#2bbb7f}\n#amt [data-cp=quick][aria-checked=true] i:before{transform:translateX(18px)}\n#amt .cpTimeline{padding-inline:var(--cpEdge)}\n#amt .cpTimeline h3{margin-bottom:6px;color:#f6f5f7;letter-spacing:-.035em;font-weight:630;font-size:20px;text-transform:none}\n#amt .cpHistory ol{margin:0;padding:0;list-style:none}\n#amt .cpHistory li{min-height:68px;display:flex;align-items:center;gap:13px;position:relative;padding:11px 0}\n#amt .cpHistory li+li:before{content:'';position:absolute;inset:0 0 auto 36px;height:.6px;background:#ffffff1a}\n#amt .cpHistory li>svg{color:#c4c3cd;margin:0 2px}\n#amt .cpHistory li>span{display:grid;gap:3px;flex:1;overflow-wrap:anywhere}\n#amt .cpHistory b{font-size:16px;font-weight:630}\n#amt .cpHistory .cpLost b,#amt .cpHistory .cpLost svg{color:#ff786e}\n#amt .cpHistory small{font-size:14px;color:#acaab6;letter-spacing:-.2px}\n#amt .cpHistory time{color:#b4b1bf;letter-spacing:-.3px;font-size:15px}\n#amt .cpHistory p{font-size:15px;padding:14px 0;color:#b9b6c1}\n#amt .cpNotice{\n position:sticky;bottom:max(15px,var(--cpBottom));width:fit-content;max-width:92%;margin:auto;\n border-radius:21px;padding:11px 16px;text-align:center;background:#313137;box-shadow:0 2px 12px #0004\n}\n@container amteam (height < 615px){\n #amt [data-cp=quick]{min-height:44px;margin-top:3px}\n #amt .cpHistory li{min-height:59px}\n}\n@container amteam (width < 365px){\n #amt .cpWords p,#amt .cpHistory small{font-size:13px}\n #amt [data-cp=quick],#amt .cpHistory b{font-size:15px}\n #amt .cpButtons{gap:7px}\n}\n/* The header responds to the available detail width, independently of the list. */\n@container amteam (min-width:560px){\n #amt .callProfile{\n  --cpEdge:clamp(24px,4.6cqw,42px);\n  --cpSize:clamp(112px,15cqh,156px);\n  --cpHead:calc(var(--cpTop) + clamp(56px,9cqh,72px))\n }\n #amt .cpBody{max-width:744px;gap:0}\n #amt .cpHero,#amt .cpTop{grid-area:auto}\n #amt .cpTop{background:var(--cpFloor);pointer-events:auto}\n #amt .cpTop button{background:#ffffff0e;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none}\n #amt .cpTop [data-cp=back]{\n  width:auto;gap:2px;margin-left:-7px;padding-right:10px;\n  background:none;color:var(--blue);font-size:17px;font-weight:510\n }\n #amt [data-cp=back] span,#amt .cpButtons button span{display:block}\n #amt .cpBadge{display:none}\n #amt .cpScene{\n  flex-direction:column;align-items:center;min-height:0;gap:13px;\n  padding:clamp(8px,2cqh,24px) var(--cpEdge) 0;text-align:center\n }\n #amt .cpPortrait{\n  position:relative;inset:auto;z-index:auto;width:var(--cpSize);height:var(--cpSize);\n  flex:none;border-radius:50%\n }\n #amt .cpPortrait .ava{font-size:40cqw;padding:0}\n #amt .cpPortrait:after{border-radius:50%;background:none;box-shadow:inset 0 0 0 1px #fff2}\n #amt .cpWords{flex:auto;max-width:100%}\n #amt .cpWords h2{font-size:clamp(27px,4cqw,34px);letter-spacing:-.9px;font-weight:660;text-shadow:none}\n #amt .cpWords p{font-size:16px;justify-content:center;color:#b5b5bf}\n #amt .cpButtons{width:100%;margin:10px 0 0;gap:12px}\n #amt .cpButtons:not(:has(button:not([hidden]))){display:none}\n #amt .cpButtons button{\n  flex:1;aspect-ratio:auto;min-height:48px;border-radius:25px;background:#158752;\n  box-shadow:inset 0 1px #ffffff18;font-size:16px;font-weight:590;letter-spacing:-.24px;\n  -webkit-backdrop-filter:none;backdrop-filter:none\n }\n #amt .cpButtons [data-cp=video]{background:#29292f}\n #amt .cpButtons svg{width:20px;height:20px}\n #amt [data-cp=quick]{\n  min-height:60px;margin-top:clamp(14px,3cqh,28px);font-size:17px;\n  border-bottom:1px solid #ffffff17\n }\n #amt [data-cp=quick] svg{color:#d0ced8}\n #amt .cpTimeline{margin-top:clamp(18px,3.8cqh,36px)}\n #amt .cpTimeline h3{margin-bottom:8px;font-size:21px;letter-spacing:-.55px}\n #amt .cpHistory li{min-height:clamp(60px,10cqh,76px)}\n #amt .cpHistory b{font-size:17px;font-weight:560}\n #amt .cpHistory small{font-size:15px}\n #amt .cpHistory time{font-weight:400;font-variant-numeric:tabular-nums}\n}\n@container amteam (min-width:560px) and (aspect-ratio >= 1/1){\n #amt .callProfile{--cpSize:clamp(76px,min(16cqw,18cqh),152px)}\n #amt .cpBody{max-width:920px}\n #amt .cpScene{flex-direction:row;gap:clamp(15px,2.7cqw,28px);text-align:left}\n #amt .cpWords{flex:1}\n #amt .cpWords p{justify-content:flex-start}\n #amt .cpButtons{width:auto;margin:0;gap:clamp(8px,1.3cqw,14px)}\n #amt .cpButtons button{flex:none;width:auto;padding-inline:clamp(14px,2.5cqw,26px)}\n #amt [data-cp=quick]{border-top:1px solid #ffffff17}\n}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .layout.withList~.callProfile{left:var(--team-list);container:callDetail / inline-size}\n}\n@container callDetail (min-width:0px){\n #amt .cpBody{\n   --cpEdge:clamp(20px,4.6cqw,42px);\n   --cpSize:clamp(76px,min(16cqw,18cqh),144px)\n }\n #amt .cpScene{gap:clamp(14px,2.7cqw,26px)}\n #amt .cpWords h2{font-size:clamp(27px,4.4cqw,34px)}\n #amt .cpWords p{font-size:15px;gap:3px 8px}\n #amt .cpButtons{gap:clamp(8px,1.4cqw,14px)}\n #amt .cpButtons button{padding-inline:clamp(14px,2.5cqw,26px)}\n}\n@container callDetail (width < 560px){\n #amt .cpBody{--cpSize:clamp(74px,min(21cqw,15cqh),104px)}\n #amt .cpScene{display:grid;grid-template-columns:auto minmax(0,1fr);gap:17px}\n #amt .cpButtons{grid-column:1/-1;width:100%;gap:10px}\n #amt .cpButtons button{flex:1;min-height:46px}\n #amt .cpTimeline{margin-top:clamp(14px,3cqh,24px)}\n #amt .cpHistory li{min-height:clamp(60px,9cqh,70px)}\n}\n@container amteam (min-width:560px) and (height < 490px){\n #amt .cpScene{padding-top:2px}\n #amt [data-cp=quick]{min-height:46px}\n #amt .cpButtons button{min-height:44px}\n}\n@media (prefers-reduced-motion:reduce){\n #amt [data-cp=quick] i,#amt [data-cp=quick] i:before{transition:none}\n}\n@media (prefers-reduced-transparency:reduce){\n #amt .cpTop button,#amt .cpBadge,#amt .cpButtons [data-cp=video]{background:#2b292e;backdrop-filter:none;-webkit-backdrop-filter:none}\n}\n\n/* Resting thumb below the live artwork, then a raised, clear optical edge.\n   The menu for chat folders keeps its independent matte finish. */\n#amt .layout .hubDock{\n  position:absolute;left:50%;transform:translateX(-50%);bottom:var(--nav-bottom);\n  width:min(420px,100% - 30px);--dock-size:65px;height:var(--dock-size);z-index:3;display:flex;gap:9px\n}\n#amt .hubDock .hubTabs{\n  position:relative;min-width:0;flex:1;padding:4px;overflow:clip;border-radius:40px;\n  touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none\n}\n#amt .hubDock .accountDock{\n  flex:0 0 var(--dock-size);height:var(--dock-size);border-radius:50%;\n  -webkit-touch-callout:none\n}\n#amt .accountDock .ava{--av:var(--dock-photo,45px)!important;box-shadow:inset 0 0 0 1px #ffffff24}\n#amt .hubDock .accountDock:active{opacity:1;transform:scale(.955)}\n#amt .tabItems{height:100%;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));position:relative}\n#amt .tabLens{\n  --lift:0;--shine:50%;position:absolute;left:4px;top:4px;bottom:4px;width:calc((100% - 8px)/3);\n  border-radius:40px;transform:translate3d(100%,0,0);pointer-events:none\n}\n#amt .tabLens::before,#amt .tabLens::after,#amt .tabLens canvas{\n  position:absolute;inset:0;display:block;width:100%;height:100%;border-radius:inherit\n}\n#amt .tabLens::before{content:'';background:#060608;opacity:calc(.58 - .51 * var(--lift))}\n/* Keep a narrow reflection on the bevel at rest. The optical map only\n   runs in motion, so labels stay sharp when the thumb settles. */\n#amt :is(.gpTabs,.shTabs,.folderScroll,.callFilter,.contactFilter){\n isolation:isolate\n}\n#amt :is(.gpTabs,.shTabs,.folderScroll,.callFilter,.contactFilter) .tabLens::before{\n background:#0b0c11;opacity:calc(.66 - .59 * var(--lift));\n box-shadow:inset 0 .85px 1px #ffffff26,inset 0 -.65px 1px #ffffff1a,0 1px 3px #0003\n}\n#amt :is(.gpTabs,.shTabs,.folderScroll,.callFilter,.contactFilter) .tabLens::after{\n opacity:calc(.12 + .88 * var(--lift))\n}\n#amt :is(.gpTabs,.shTabs,.callFilter,.contactFilter){overflow:clip}\n#amt .folderScroll:not(.canScroll){overflow:clip}\n/* Allow the raised lens to settle completely before clipping again. */\n#amt :is(.hubTabs,.gpTabs,.shTabs,.folderScroll:not(.canScroll),.callFilter,.contactFilter).isRaised{overflow:visible}\n#amt :is(.gpTabs,.shTabs,.folderScroll,.callFilter,.contactFilter).isLifting button{cursor:grabbing}\n#amt .tabLens canvas{opacity:var(--lift);box-shadow:0 3px 7px #0004,0 0 0 .65px #000b,inset 0 0 4px #0008}\n#amt .tabLens::after{\n  content:'';opacity:var(--lift);\n  background:radial-gradient(ellipse 29% 4px at var(--shine) 0%,#fffffff2,transparent),\n    radial-gradient(ellipse 25% 3px at calc(100% - var(--shine)) 100%,#e0eeffbf,transparent);\n  box-shadow:inset 0 0 0 .6px #ffffff42\n}\n#amt .hubTabs .hubTab{\n  position:relative;flex-direction:column;gap:3px;border-radius:36px;line-height:1.15;\n  font-size:12px;font-weight:500;letter-spacing:-.12px;color:#fafafa;transition:color .14s;touch-action:none\n}\n#amt .hubTabs .hubTab:active{opacity:1;transform:none}\n#amt .hubTabs:not(.isLifting) .hubTab[aria-current=page],#amt .hubTabs .hubTab.isTarget{color:#5896ff}\n#amt .tabIcon{position:relative;display:grid;place-items:center;width:27px;height:26px}\n#amt .tabIcon svg{overflow:visible}\n#amt .tabIcon svg :is(path,circle){transform-box:fill-box;transform-origin:center}\n#amt .hubTab[data-tab=calls] path[opacity]{transform-origin:bottom left}\n@media (prefers-reduced-motion:no-preference){\n #amt .hubTabs:not(.isLifting) .hubTab:active .tabIcon svg{transform:scale(.91)}\n}\n#amt .tabIcon b{position:absolute;left:84%;top:-5px;color:#fff;background:#f45150;font-size:12px;line-height:18px;font-weight:630;border-radius:12px;min-width:18px;padding-inline:4px;text-align:center;box-shadow:0 0 0 .75px #0002;pointer-events:none}\n#amt .hubTabs.isLifting .hubTab{cursor:grabbing}\n#amt .hubTabs:is(.isLifting,.isTravelling) .tabLens{will-change:transform}\n@container amteam (min-width:700px) and (aspect-ratio >= 1/1){\n #amt .layout:is([data-view=chats],.withList) .hubDock{left:calc(var(--team-list)/2);width:calc(var(--team-list) - 24px)}\n}\n@container amteam (max-height:490px){\n #amt .layout .hubDock{--dock-size:56px;--dock-photo:39px;bottom:5px}\n #amt .hubTabs .hubTab{gap:0}\n #amt .tabIcon b{top:-3px}\n}\n@container amteam (max-width:359px) or ((min-width:700px) and (max-width:931px) and (aspect-ratio >= 1/1)){\n #amt .layout .hubDock{gap:7px}\n #amt .hubTabs .hubTab{font-size:11px}\n #amt .hubTabs .tabIcon b{left:74%;font-size:11px}\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #amt .tabLens::before{background:#09090b;opacity:1}\n #amt .tabLens::after,#amt .tabLens canvas{display:none}\n #amt .tabItems{filter:none!important}\n}\n\n/* Only the list moves. The folder controls and dock stay in place. */\n#amt .inbox>.rows{touch-action:pan-y pinch-zoom}\n#amt .inbox>.fdAdjacent{\n position:absolute;inset:auto 0 auto;overflow:hidden;overflow-anchor:none;background:var(--page);pointer-events:none;\n contain:layout paint;user-select:none;-webkit-user-select:none\n}\n#amt .fdAdjacent .swipeRow:has(>.pinned){background:var(--header);--page:var(--header)}\n#amt .fdAdjacent .chatRow .col{overflow:hidden}\n#amt .chatKinds{margin:0 var(--hub-pad) var(--list-space);display:flex;height:var(--list-control);flex:none;gap:7px;isolation:isolate;container:folderbar / inline-size}\n#amt .folderScroll,#amt .folderNew{\n position:relative;border-radius:24px\n}\n#amt .folderScroll{\n flex:1;min-width:0;scrollbar-width:none;overscroll-behavior-x:contain;touch-action:pan-y pinch-zoom;\n -webkit-user-select:none;user-select:none;-webkit-touch-callout:none\n}\n#amt .folderScroll.canScroll{overflow-x:auto;overflow-y:hidden;touch-action:pan-x pinch-zoom}\n#amt .folderScroll::-webkit-scrollbar{display:none}\n#amt .fdTrack{position:relative;width:max-content;min-width:100%;height:100%;padding:3px}\n#amt .canScroll .fdTrack{\n overflow:clip;\n mask-image:linear-gradient(to right,transparent var(--fd-start),black calc(var(--fd-start) + 16px),black calc(var(--fd-end) - 16px),transparent var(--fd-end))\n}\n#amt .fdTrack .tabItems{display:flex}\n#amt .fdTrack .fdLens{inset:3px auto 3px 3px;transform:none;width:0}\n#amt .folderScroll:is(.isLifting,.isTravelling) .fdLens{will-change:transform}\n#amt .folderNew{width:42px;flex:none;color:#eee}\n#amt .folderNew>span{display:grid;place-items:center;position:relative;width:100%;height:100%}\n#amt .folderNew .tabLens{inset:0;width:100%;transform:scale(calc(.91 + .09 * var(--lift)));transition:transform .19s cubic-bezier(.15,.83,.26,1)}\n#amt .folderNew .tabLens::before{display:none}\n#amt .folderNew .tabLens canvas,#amt .folderNew .tabLens::after{transition:opacity .15s}\n#amt .folderNew:active,#amt .fdTab:active{transform:none;opacity:1}\n#amt .fdTab{font-size:15px;letter-spacing:-.25px;font-weight:500;white-space:nowrap;line-height:20px;gap:5px;padding:0 10px;border-radius:24px;flex:1 0 auto;min-width:50px;max-width:198px;color:#ceced3;transition:color .14s}\n#amt .fdTab:only-child{max-width:none}\n#amt .folderScroll:not(.isLifting) [aria-pressed=true],#amt .fdTab.isTarget{color:white}\n#amt .folderScroll.isLifting button{cursor:grabbing}\n\n#amt .fdTab b{color:#fff;background:#518bf0;border-radius:20px;min-width:18px;padding:0 5px;text-align:center;line-height:18px;font-size:12px;font-weight:560}\n#amt .fdTab b.silent{background:#68686c}\n#amt .fdTab.fdFiltered span{color:#86b9ff}\n#amt .fdTab.fdFiltered:after{content:'';width:5px;height:5px;border-radius:50%;background:#79b7ff}\n@container folderbar (max-width:319px){\n #amt .fdTab{font-size:14px;padding-inline:6px;gap:3px}\n #amt .fdTab b{min-width:16px;line-height:16px;font-size:11px;padding:0 4px}\n #amt .folderNew{width:38px;height:38px;align-self:center}\n}\n@container folderbar (min-width:284px) and (max-width:319px){\n #amt .canScroll .fdTab{padding-inline:4px;font-size:13.5px}\n}\n#amt [data-tint]{--tint:#6aaaff}\n#amt [data-tint=green]{--tint:#65d681}\n#amt [data-tint=orange]{--tint:#ffa443}\n#amt [data-tint=red]{--tint:#ff7676}\n#amt [data-tint=purple]{--tint:#ba94ff}\n#amt [data-tint=cyan]{--tint:#4ed2dc}\n#amt [data-tint=pink]{--tint:#fa75ad}\n#amt .chatRow .fdLabel{font-size:10px;font-weight:600;letter-spacing:.1px;line-height:16px;flex:0 1 auto;padding:0 5px;max-width:28%;border-radius:5px;background:color-mix(in srgb,var(--tint) 17%,transparent);color:var(--tint)}\n#amt .fdLayer{--fdTop:var(--team-top,env(safe-area-inset-top,0px));--fdBottom:var(--team-bottom,env(safe-area-inset-bottom,0px));position:absolute;inset:0;isolation:isolate;z-index:18;color:#fafafa;overflow:hidden}\n#amt .fd-context{top:var(--fdTop);bottom:var(--fdBottom)}\n#amt .fdMenu{position:absolute;border-radius:var(--menu-radius);padding:6px;width:min(254px,calc(100% - 18px));max-height:calc(100% - 18px);overflow:auto;overscroll-behavior:contain;}\n#amt .fdMenu button,#amt .fdGroup>button,#amt .fdPrimary{justify-content:flex-start;gap:14px;padding:0 14px;min-height:44px;width:100%;border-radius:18px;font-size:16px;font-weight:450;letter-spacing:-.24px}\n#amt .fdMenu hr{border:0;border-bottom:1px solid #fff3;margin:4px 11px}\n#amt .fdMenu button:active,#amt .fdGroup button:active{background:#ffffff1a}\n#amt .fdLayer .fdRed,#amt .fdContent .fdError{color:#ff6966}\n#amt .fd-sheet{display:flex;align-items:flex-end;justify-content:center;background:var(--glass-veil);padding:calc(8px + var(--fdTop)) 7px calc(7px + var(--fdBottom))}\n#amt .fdSheet{display:flex;flex-direction:column;max-height:100%;width:min(100%,459px);border-radius:var(--panel-radius);overflow:hidden}\n#amt .fdHead{display:grid;grid-template-columns:44px 1fr 44px;align-items:center;padding:13px 14px;gap:6px}\n#amt .fdTool{height:44px;width:44px;border-radius:50%}\n#amt .fdContent{padding:0 15px 20px}\n#amt .fdGroup{border-radius:20px;overflow:hidden}\n#amt .fdGroup>button{color:#78b1ff;min-height:51px;gap:11px;font-weight:400;letter-spacing:-.16px}\n#amt .fdGroup>button+button,#amt .fdOrderLine+.fdOrderLine{border-top:1px solid #fff1;border-top-left-radius:0;border-top-right-radius:0}\n#amt .fdOrder{position:relative;margin-top:16px}\n#amt .fdOrder:empty{display:none}\n#amt .fdOrderLine{display:flex;align-items:center;padding:3px 0 3px 14px;position:relative}\n#amt .fdOrderLine.held{background:#414147;border-radius:16px;box-shadow:0 6px 18px #0004;z-index:2}\n#amt .fdOrderLine i{width:9px;height:9px;border-radius:50%;background:var(--tint)}\n#amt .fdOrderLine i[data-tint=\"\"]{background:#77787e}\n#amt .fdOrderLine button:first-of-type{flex:1;justify-content:flex-start;padding:0 8px;min-height:44px;font-size:16px;font-weight:500}\n#amt .fdOrderLine button span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n#amt .fdOrderLine button.fdTool{background:none;box-shadow:none;color:#b9b9be;flex:none;width:39px}\n#amt .fdOrderLine button[disabled]{opacity:.24}\n#amt .fdOrderLine [data-fd=drag]{touch-action:none;cursor:grab}\n#amt .fdContent p{margin:9px 5px 16px;font-size:14px;font-weight:400;line-height:1.4;color:#aaaab1;overflow-wrap:anywhere}\n#amt .fdContent h3{margin:2px 6px;font-size:18px;overflow-wrap:anywhere}\n#amt .fdContent input.fdCode{width:100%;padding:14px 12px;border-radius:16px;font-weight:400;text-align:center}\n#amt .fdContent input.fdCode[readonly]{font-family:ui-monospace,monospace;font-size:clamp(12px,3.8cqw,15px);padding-inline:7px;letter-spacing:-.3px}\n#amt .fdContent .fdPrimary{justify-content:center;color:#75b5ff;background:#538df01f;margin-top:12px}\n#amt .fdContent .fdPrimary.fdRed{color:#ff6966;background:#ff696619}\n#amt .fdContent .fdSend{min-height:48px;border-radius:24px;font-weight:500;gap:8px}\n#amt .fdSend span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n#amt .fd-picker .fdSheet{height:min(100%,565px)}\n#amt .fd-picker .fdContent{display:flex;flex-direction:column;flex:1;padding-bottom:14px}\n#amt .fdFind{height:44px;display:flex;align-items:center;gap:8px;padding:0 12px;flex:none;color:#a6a6af;border-radius:22px;margin-bottom:9px}\n#amt .fdFind input{flex:1;min-width:0;height:100%;color:white;caret-color:#66adff}\n#amt .fdFind input:focus-visible{outline:0}\n#amt .fdFind:focus-within{box-shadow:inset 0 0 0 1px #549eff}\n#amt .fdTargets{flex:1}\n#amt .fdTargets h3{margin:14px 9px 5px;color:#aaaab1;font-size:14px;font-weight:600}\n#amt .fdTargets p{text-align:center;margin:32px 0}\n#amt .fdTargets .fdTarget{width:100%;padding:8px 10px 8px 7px;gap:12px;text-align:left;border-radius:17px}\n#amt .fdTarget>span:nth-child(2){flex:1}\n#amt .fdTarget strong{font-size:16px;font-weight:600;letter-spacing:-.25px}\n#amt .fdTarget small{color:#aaaab1;font-size:13px;margin-top:2px}\n#amt .fdTarget i{display:grid;place-items:center;flex:none;width:23px;height:23px;border-radius:50%;box-shadow:inset 0 0 0 1.5px #66666d;color:transparent}\n#amt .fdTarget[aria-pressed=true]{background:#4087ee26}\n#amt .fdTarget[aria-pressed=true] i{background:#267ff2;box-shadow:none;color:white}\n#amt .fdTarget i svg{stroke-width:2.7}\n#amt .fd-picker .fdError{margin-bottom:0;text-align:center}\n@media (hover:hover){#amt .fdTarget[aria-pressed=false]:hover{background:#ffffff0b}}\n@container amteam (max-height:380px){\n #amt .fd-picker .fdHead{padding-block:5px}\n #amt .fd-picker .fdContent{padding-bottom:7px}\n #amt .fd-picker .fdSend{margin-top:5px;min-height:44px}\n}\n#amt .fdLayer[aria-busy=true]{cursor:progress}\n@container amteam (min-width:700px){#amt .fd-sheet{align-items:center}}\n@container amteam (max-height:510px){\n #amt .folderNew{width:36px;height:36px}\n}\n@media (hover:hover){#amt .fdMenu button:not(:disabled):hover,#amt .fdGroup button:not(:disabled):hover{background:#ffffff12}}\n\n\n#amt .fePage{\n --fe-blue:#55aaff;--fe-edge:clamp(14px,4cqw,22px);--fe-max:658px;\n position:absolute;inset:0;display:flex;flex-direction:column;min-height:0;\n background:#1c1c1e;color:#f9f9fb;font-size:16px;line-height:1.26;\n padding:var(--team-top,env(safe-area-inset-top,0px)) env(safe-area-inset-right,0px) 0 env(safe-area-inset-left,0px);\n}\n#amt .feBar,#amt .feFind,#amt .feInner,#amt .feError{max-width:var(--fe-max);width:100%;margin-inline:auto;padding-inline:var(--fe-edge)}\n#amt .feBar{display:grid;grid-template-columns:44px minmax(0,1fr) 44px;align-items:center;gap:6px;min-height:64px;flex-shrink:0}\n#amt .feDone svg,#amt .feTick svg,#amt .feColor svg{stroke-width:2.6}\n#amt .feError{color:var(--red);font-size:13px;text-align:center;padding-block:4px 8px;overflow-wrap:anywhere}\n#amt .feBody{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;scrollbar-width:none;overflow-anchor:none}\n#amt .feBody::-webkit-scrollbar{display:none}\n#amt .feInner{padding-block:12px calc(24px + var(--team-bottom,env(safe-area-inset-bottom,0px)))}\n#amt .fePage section+section{margin-top:24px}\n#amt .fePage h3{margin:0 12px 8px;font-size:14px;font-weight:590;color:#aaaab1;letter-spacing:-.25px}\n#amt .feGroup{border-radius:21px;overflow:hidden}\n#amt .fePage .feField{display:flex;align-items:center;gap:9px;min-height:50px;padding:0 4px 0 16px}\n#amt .feField input{min-width:0;flex:1;height:44px;caret-color:var(--fe-blue);outline:0}\n#amt .feField .feName{font-size:17px}\n#amt .feCount{font-size:12px;color:#a6a6af;font-variant-numeric:tabular-nums}\n#amt .feName[aria-invalid=true]+.feCount{color:var(--red)}\n#amt .fePage .feSmile,#amt .fePage .feClear{color:#a6a6af;width:44px;height:44px;border-radius:50%}\n#amt .fePage .feSmile[aria-expanded=true]{color:var(--fe-blue)}\n#amt .fePage .feGlyphs,#amt .fePage .feColors{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));align-items:center;padding:5px clamp(4px,2cqw,14px)}\n#amt .feGlyphs{border-top:1px solid #ffffff0f}\n#amt .fePage .feGlyph{font-size:22px;height:42px}\n#amt .fePage .feRow{width:100%;position:relative;display:flex;justify-content:flex-start;align-items:center;gap:11px;min-height:53px;padding:6px 15px 6px 3px}\n#amt .feRow+.feRow:before,#amt .feRows>.feRow:first-child:before{content:'';position:absolute;inset:0 0 auto 56px;height:1px;background:#ffffff16;transform:scaleY(.75)}\n#amt .fePage .feAdd,#amt .fePage .feMore{color:var(--fe-blue);font-weight:400;padding-left:17px;gap:16px;min-height:50px}\n#amt .fePage .feMore{font-size:15px}\n#amt .fePage .feMinus{width:44px;height:44px;flex:none;margin-right:-4px}\n#amt .feMinus span{height:20px;width:20px;display:grid;place-items:center;background:#ff514d;border-radius:50%}\n#amt .feMinus span:before{content:'';width:11px;height:2px;background:#fff;border-radius:3px}\n#amt .feType{flex:none;display:grid;place-items:center;color:#fff;background:var(--action);box-shadow:var(--glass-rim);height:36px;width:36px;border-radius:50%}\n#amt .feLabel{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600;letter-spacing:-.3px}\n#amt .fePage .feColor{height:44px;border-radius:50%;color:#fff}\n#amt .feColor span{\n width:clamp(23px,7.3cqw,30px);aspect-ratio:1;border-radius:50%;display:grid;place-items:center;\n background:var(--fe-tone);box-shadow:inset 0 0 0 1px #ffffff18;transition:box-shadow .16s,transform .18s\n}\n#amt .feColor svg,#amt .feTick svg{opacity:0;transform:scale(.4);transition:transform .23s cubic-bezier(.15,1.55,.5,1),opacity .15s}\n#amt .feColor:first-child span{color:#b4b4ba;box-shadow:inset 0 0 0 1.5px #78787e}\n#amt .feColor[aria-pressed=true] span{box-shadow:0 0 0 2px #2c2c2e,0 0 0 4px var(--fe-tone)}\n#amt .feColor:first-child[aria-pressed=true] span{color:#fff;background:#606068;box-shadow:0 0 0 2px #2c2c2e,0 0 0 4px #a0a0a7}\n#amt .feColor:first-child svg,#amt .feColor[aria-pressed=true] svg,#amt .feChoice[aria-pressed=true] .feTick svg{opacity:1;transform:none}\n#amt .feFind{padding-block:3px 4px}\n#amt .feFind .feField{min-height:42px;padding:0 0 0 13px;border-radius:16px;color:#a2a2a9}\n#amt .feFind .feSearch{color:#fff}\n#amt .fePage .feChoice{padding:8px 14px;min-height:56px}\n#amt .feChoice .feType{height:40px;width:40px}\n#amt .feChoice+.feChoice:before{left:65px}\n#amt .feTick{width:23px;height:23px;flex:none;display:grid;place-items:center;box-shadow:inset 0 0 0 1.5px #66666d;border-radius:50%;transition:background .16s,box-shadow .16s}\n#amt .feChoice[aria-pressed=true] .feTick{box-shadow:none;background:#1689fa}\n#amt .feEmpty{color:#aaaab0;font-size:15px;padding:28px 8px;text-align:center}\n@container amteam (max-height:460px){\n #amt .feBar{min-height:52px}\n #amt .feInner{padding-top:6px}\n #amt .fePage section+section{margin-top:16px}\n}\n@media (prefers-reduced-motion:reduce){\n #amt .fePage *,#amt .fePage *:before{transition:none!important}\n}\n\n/* AMBAR · раздел «Контакты · Звонки · Чаты»: обвязка пакета под мини-приложение. Идёт последней,\n   после стилей пакета. Здесь только то, чего у стенда нет: место на странице, отступы телеграма,\n   клавиатура и экраны загрузки и сбоя. Стрелку выхода из раздела рисует сам пакет. */\n\n/* Корень живёт в теневом дереве: стили страницы сюда не заходят, наши — не выходят.\n   Высоту слоя среди прочих назначает страница: #ambarTeam{z-index:…}. */\n:host{all:initial;position:fixed;inset:0;display:block;overflow:hidden;z-index:200;background:#0b0b10;\n --team-top:var(--safe-top,0px);--team-bottom:var(--safe-bottom,0px)}\n/* Закрыт — остаётся на месте невидимым: display:none терял бы место в списках. */\n:host([data-open=\"0\"]){visibility:hidden;pointer-events:none}\n.tmBox{position:absolute;top:0;left:0;right:0;height:100%}\n.tmBox.typing,.tmBox.sheet{height:var(--vh,100%);transform:translateY(var(--vo,0px))}\n.tmBox.kb{--team-bottom:0px}\n#amt{-webkit-touch-callout:none}\n#amt :is(.words,.transcript,.shTranscript){-webkit-touch-callout:default}\n\n/* Окна и меню сообщения не заходят под кнопки телеграма и под полосу «домой». */\n#amt .overlay{padding-top:calc(14px + var(--team-top));padding-bottom:calc(14px + var(--team-bottom))}\n#amt .profileShade{padding-top:calc(12px + var(--team-top));padding-bottom:calc(12px + var(--team-bottom))}\n#amt .anchored .context{max-height:calc(100% - 24px - var(--team-top) - var(--team-bottom))}\n@media (max-height:490px){#amt .overlay{padding-top:calc(5px + var(--team-top));padding-bottom:calc(5px + var(--team-bottom))}}\n\n/* Длинное имя в «Звонках» обрезается многоточием, а не раздвигает страницу за край узкого экрана. */\n#amt .hubPane{min-width:0}\n\n/* Микрофон ещё не разрешён — первой строкой в «Звонках». */\n#amt .micAsk{width:100%;min-height:48px;margin:2px 0 9px;padding:0 14px;gap:11px;border-radius:20px;justify-content:flex-start;font-weight:610;color:#f2effa}\n#amt .micAsk span{flex:1}\n#amt .micAsk>svg:first-child{color:var(--blue)}\n#amt .micAsk>svg:last-child{color:#c3bfcb}\n\n/* Пока едут данные — строки на месте, вместо слов серые полоски. */\n#amt .tmRow{display:flex;align-items:center;gap:12px;min-height:66px}\n#amt .rows>.tmRow{min-height:80px;padding-inline:var(--hub-pad)}\n#amt .tmRow i{width:var(--av);height:var(--av);border-radius:50%;flex:none}\n#amt .tmRow span{flex:1;display:flex;flex-direction:column;gap:9px}\n#amt .tmRow b{height:11px;border-radius:6px;width:min(190px,58%)}\n#amt .tmRow b+b{height:9px;width:min(120px,36%)}\n#amt .tmRow :is(i,b){background:#ffffff12;animation:tmPulse 1.25s ease-in-out infinite alternate}\n@keyframes tmPulse{to{background:#ffffff24}}\n@media (prefers-reduced-motion:reduce){#amt .tmRow :is(i,b){animation:none}}\n\n/* Сбой загрузки: картинка общая для всех приложений (vendor/ambar-fail.js), её стили — сюда. */\n#amt .tmFail{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 24px calc(82px + var(--nav-bottom))}\n/* Рядом с картинкой сбоя всплывающая строка о том же не нужна. */\n#amt:has(.tmFail) .note{display:none}\n#amt .tmFail .lf{display:flex;flex-direction:column;align-items:center;text-align:center}\n#amt .tmFail .lf-pic{width:214px;max-width:70%;height:auto}\n#amt .tmFail .lf-t{margin-top:14px;font-size:21px;font-weight:700;line-height:1.2;letter-spacing:-.3px;color:#f1f2f6}\n#amt .tmFail .lf-s{margin-top:8px;font-size:14px;line-height:1.5;color:#a19dac;max-width:270px}\n#amt .tmRetry{margin-top:18px;min-height:46px;padding:0 24px;border-radius:24px;background:#5088ef;color:#fff;font-weight:620}\n#amt .tmCover{flex:1;padding:0 34px calc(82px + var(--nav-bottom));font-size:16px;color:#d9d5e2}\n#amt .tmCover svg{color:var(--blue)}\n\n/* Документ в сообщении: у облачка и у кнопки файла внутри него в пакете одно имя класса, и поля\n   кнопки (5px 0, мелкий кегль) доставались облачку — текст прилипал к краю. Возвращаем поля облачка. */\n#amt .bub.file{padding:7px 10px;font-size:var(--message-size)}\n#amt .bub.file:has(.messageMeta){padding-bottom:4px}\n@container amteam (max-width:354px){#amt .bub.file{font-size:17px}}\n/* Подсказку о допустимых знаках в имени показывает сама ошибка. */\n#amt .accountHelp:empty{display:none}\n#amt .themeCard .symbol svg{margin-inline:auto}\n";
const icons={"Mic":"<path d=\"M12 19v3\"/><path d=\"M19 10v2a7 7 0 0 1-14 0v-2\"/><rect x=\"9\" y=\"2\" width=\"6\" height=\"13\" rx=\"3\"/>","Square":"<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/>","ArrowUp":"<path d=\"m5 12 7-7 7 7\"/><path d=\"M12 19V5\"/>","Play":"<path d=\"M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z\"/>","Pause":"<rect x=\"14\" y=\"3\" width=\"5\" height=\"18\" rx=\"1\"/><rect x=\"5\" y=\"3\" width=\"5\" height=\"18\" rx=\"1\"/>","Trash2":"<path d=\"M10 11v6\"/><path d=\"M14 11v6\"/><path d=\"M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6\"/><path d=\"M3 6h18\"/><path d=\"M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2\"/>","LockKeyhole":"<circle cx=\"12\" cy=\"16\" r=\"1\"/><rect x=\"3\" y=\"10\" width=\"18\" height=\"12\" rx=\"2\"/><path d=\"M7 10V7a5 5 0 0 1 10 0v3\"/>","ChevronLeft":"<path d=\"m15 18-6-6 6-6\"/>","ChevronUp":"<path d=\"m18 15-6-6-6 6\"/>","X":"<path d=\"M18 6 6 18\"/><path d=\"m6 6 12 12\"/>","MailOpen":"<path d=\"M21.2 8.4c.5.38.8.97.8 1.6v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V10a2 2 0 0 1 .8-1.6l8-6a2 2 0 0 1 2.4 0l8 6Z\"/><path d=\"m22 10-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 10\"/>","MailCheck":"<path d=\"M22 13V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v12c0 1.1.9 2 2 2h8\"/><path d=\"m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7\"/><path d=\"m16 19 2 2 4-4\"/>","Phone":"<path d=\"M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384\"/>","Download":"<path d=\"M12 15V3\"/><path d=\"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4\"/><path d=\"m7 10 5 5 5-5\"/>","Plus":"<path d=\"M5 12h14\"/><path d=\"M12 5v14\"/>","Camera":"<path d=\"M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z\"/><circle cx=\"12\" cy=\"13\" r=\"3\"/>","Image":"<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\" ry=\"2\"/><circle cx=\"9\" cy=\"9\" r=\"2\"/><path d=\"m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21\"/>","Images":"<path d=\"m22 11-1.296-1.296a2.4 2.4 0 0 0-3.408 0L11 16\"/><path d=\"M4 8a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2\"/><circle cx=\"13\" cy=\"7\" r=\"1\" fill=\"currentColor\"/><rect x=\"8\" y=\"2\" width=\"14\" height=\"14\" rx=\"2\"/>","Copy":"<rect width=\"14\" height=\"14\" x=\"8\" y=\"8\" rx=\"2\" ry=\"2\"/><path d=\"M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2\"/>","MessagesSquare":"<path d=\"M16 10a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 14.286V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z\"/><path d=\"M20 9a2 2 0 0 1 2 2v10.286a.71.71 0 0 1-1.212.502l-2.202-2.202A2 2 0 0 0 17.172 19H10a2 2 0 0 1-2-2v-1\"/>","MessageCircle":"<path d=\"M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719\"/>","Check":"<path d=\"M20 6 9 17l-5-5\"/>","CheckCheck":"<path d=\"M1.5 12.5 6 17 16.5 6.5\"/><path d=\"M12 17 22.5 6.5\"/>","CirclePlay":"<path d=\"M9 9.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997A1 1 0 0 1 9 14.996z\"/><circle cx=\"12\" cy=\"12\" r=\"10\"/>","UsersRound":"<path d=\"M18 21a8 8 0 0 0-16 0\"/><circle cx=\"10\" cy=\"8\" r=\"5\"/><path d=\"M22 20c0-3.37-2-6.5-4-8a5 5 0 0 0-.45-8.3\"/>","ChevronRight":"<path d=\"m9 18 6-6-6-6\"/>","Search":"<path d=\"m21 21-4.34-4.34\"/><circle cx=\"11\" cy=\"11\" r=\"8\"/>","SquarePen":"<path d=\"M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7\"/><path d=\"M18.375 2.625a1 1 0 0 1 3 3l-9.013 9.014a2 2 0 0 1-.853.505l-2.873.84a.5.5 0 0 1-.62-.62l.84-2.873a2 2 0 0 1 .506-.852z\"/>","Layers":"<path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\"/><path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\"/><path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\"/>","MoonStar":"<path d=\"M18 5h4\"/><path d=\"M20 3v4\"/><path d=\"M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401\"/>","Headset":"<path d=\"M3 11h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5Zm0 0a9 9 0 1 1 18 0m0 0v5a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3Z\"/><path d=\"M21 16v2a4 4 0 0 1-4 4h-5\"/>","Ellipsis":"<circle cx=\"12\" cy=\"12\" r=\"1\"/><circle cx=\"19\" cy=\"12\" r=\"1\"/><circle cx=\"5\" cy=\"12\" r=\"1\"/>","ArrowDown":"<path d=\"M12 5v14\"/><path d=\"m19 12-7 7-7-7\"/>","Pencil":"<path d=\"M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z\"/><path d=\"m15 5 4 4\"/>","Paperclip":"<path d=\"m16 6-8.414 8.586a2 2 0 0 0 2.829 2.829l8.414-8.586a4 4 0 1 0-5.657-5.657l-8.379 8.551a6 6 0 1 0 8.485 8.485l8.379-8.551\"/>","Reply":"<path d=\"M20 18v-2a4 4 0 0 0-4-4H4\"/><path d=\"m9 17-5-5 5-5\"/>","Trash":"<path d=\"M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6\"/><path d=\"M3 6h18\"/><path d=\"M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2\"/>","FileText":"<path d=\"M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z\"/><path d=\"M14 2v5a1 1 0 0 0 1 1h5\"/><path d=\"M10 9H8\"/><path d=\"M16 13H8\"/><path d=\"M16 17H8\"/>","Music":"<path d=\"M9 18V5l12-2v13\"/><circle cx=\"6\" cy=\"18\" r=\"3\"/><circle cx=\"18\" cy=\"16\" r=\"3\"/>","File":"<path d=\"M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z\"/><path d=\"M14 2v5a1 1 0 0 0 1 1h5\"/>","UserRoundMinus":"<path d=\"M2 21a8 8 0 0 1 13.292-6\"/><circle cx=\"10\" cy=\"8\" r=\"5\"/><path d=\"M22 19h-6\"/>","UserRoundPlus":"<path d=\"M2 21a8 8 0 0 1 13.292-6\"/><circle cx=\"10\" cy=\"8\" r=\"5\"/><path d=\"M19 16v6\"/><path d=\"M22 19h-6\"/>","LogOut":"<path d=\"m16 17 5-5-5-5\"/><path d=\"M21 12H9\"/><path d=\"M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4\"/>","UserRound":"<circle cx=\"12\" cy=\"8\" r=\"5\"/><path d=\"M20 21a8 8 0 0 0-16 0\"/>","ChevronDown":"<path d=\"m6 9 6 6 6-6\"/>","Crown":"<path d=\"M11.562 3.266a.5.5 0 0 1 .876 0L15.39 8.87a1 1 0 0 0 1.516.294L21.183 5.5a.5.5 0 0 1 .798.519l-2.834 10.246a1 1 0 0 1-.956.734H5.81a1 1 0 0 1-.957-.734L2.02 6.02a.5.5 0 0 1 .798-.519l4.276 3.664a1 1 0 0 0 1.516-.294z\"/><path d=\"M5 21h14\"/>","Star":"<path d=\"M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z\"/>","CarFront":"<path d=\"m21 8-2 2-1.5-3.7A2 2 0 0 0 15.646 5H8.4a2 2 0 0 0-1.903 1.257L5 10 3 8\"/><path d=\"M7 14h.01\"/><path d=\"M17 14h.01\"/><rect width=\"18\" height=\"8\" x=\"3\" y=\"10\" rx=\"2\"/><path d=\"M5 18v2\"/><path d=\"M19 18v2\"/>","Pin":"<path d=\"m15 3 6 6-2 2-1.6-.4-4.1 4.1.1 3.3-1.5 1.5-7.4-7.4L6 10.6l3.3.1 4.1-4.1L13 5zM8 16l-5 5\"/>","PinOff":"<path d=\"M3 3l18 18M8 16l-5 5m9-14 1.5-1.5L13 5l2-2 6 6-2 2-1.6-.4L16 12M9 10.7l-3-.1-1.5 1.5 7.4 7.4 1.5-1.5-.1-3.3\"/>","Forward":"<path d=\"M21 11 13 4v4C6.5 8 3.5 12 3 19c3-4 5.5-5 10-5v4l8-7Z\"/>","CircleCheck":"<circle cx=\"12\" cy=\"12\" r=\"9.25\"/><path d=\"m8 12.2 2.7 2.8L16 9.5\"/>","BookTab":"<g fill=\"currentColor\" stroke=\"none\"><circle cx=\"10\" cy=\"7\" r=\"4.6\"/><path d=\"M1 19.8C1 15.7 5.2 13 10 13s9 2.7 9 6.8c0 1.3-.9 1.9-2.2 1.9H3.2C1.9 21.7 1 21.1 1 19.8Z\"/><path d=\"M15.2 3.2c5.9-.5 7.5 7 1.4 8.6l-1.6-.3a6.8 6.8 0 0 0 .2-8.3Zm2.1 10C21 13.5 24 16 24 19c0 1.5-1.2 2-3.1 2 .7-3.3-1.1-6-3.6-7.8Z\"/></g>","PhoneTab":"<path stroke=\"none\" fill=\"currentColor\" d=\"M4.6 1.8c1-.7 2.3-.5 3 .6l2.2 4.1c.6 1 .5 1.8-.2 2.5L8.1 10.6c-.3.4-.2.9.1 1.4a15 15 0 0 0 4 4c.5.3 1 .4 1.4.1l1.6-1.6c.7-.7 1.5-.8 2.5-.2l4.1 2.2c1.1.7 1.3 2 .6 3-1 1.6-2.3 3.1-4.9 3.1-3.1 0-7.2-2.4-10.7-5.8C3.4 13.3 1 9.2 1 6.1c0-2 2-3.5 3.6-4.3Z\"/>","ChatTab":"<g stroke=\"none\" fill=\"currentColor\"><path d=\"M9.6 2C4.8 2 1 5.3 1 9.6c0 2.3 1.2 4.4 3.4 5.9-.2 1.5-1 2.9-1.8 3.7 1.8 0 4-.8 5-2.3l2 .2c4.8 0 8.6-3.3 8.6-7.5S14.4 2 9.6 2Z\"/><path d=\"M19.5 7.8C25 11 24 17.6 20.7 19.1c.4 1.6.9 2.2 1.8 3.2-2.1-.1-3.7-.9-4.9-2-2.8.4-5.2-.1-7.1-1.5C16 18.4 21 14 19.5 7.8Z\"/></g>","ArrowIn":"<path d=\"M19 5 5 19M5 8v11h11\"/>","ArrowOut":"<path d=\"M5 19 19 5M8 5h11v11\"/>","HubVideo":"<rect x=\"2\" y=\"5\" width=\"13.5\" height=\"14\" rx=\"3.5\"/><path d=\"m15.5 10 5-3.5q1.5-1 1.5.6v9.8q0 1.6-1.5.6l-5-3.5Z\"/>","AddCall":"<path d=\"M3 3h4l2.4 5.2-2 2.1a16 16 0 0 0 6.3 6.3l2.1-2L21 17v4q-1 1-3 1C10.7 21.2 2.8 13.3 2 6q0-2 1-3ZM17.5 2v8M13.5 6h8\" />","SoundOn":"<path d=\"M3 9h4l5-4v14l-5-4H3z\" fill=\"currentColor\"/><path d=\"M16 8.5a5 5 0 0 1 0 7m3-10a9 9 0 0 1 0 13\"/>","SoundOff":"<path d=\"M3 9h4l5-4v14l-5-4H3z\" fill=\"currentColor\"/><path d=\"m16 10 5 5m0-5-5 5\"/>","ReadChat":"<path d=\"M4 20.5 5 17a8 8 0 0 1-2-5.3C3 7 7 3.5 12 3.5s9 3.5 9 8.2-4 8.1-9 8.1a10 10 0 0 1-4-.7z\"/>","UnreadChat":"<path d=\"M12 3.8C7 3.8 3 7 3 11.6a8 8 0 0 0 2 5.3l-1 3.6 4-1.4a11 11 0 0 0 4 .7c5 0 9-3.4 9-8.1\"/><circle fill=\"currentColor\" cx=\"18\" cy=\"5.6\" r=\"3\"/>","BoxIn":"<rect x=\"2.5\" y=\"4\" width=\"19\" height=\"4\" rx=\"1\"/><path d=\"M4 8v10c0 1.3.8 2 2 2h12c1.2 0 2-.7 2-2V8M9 12h6\"/>","BoxOut":"<path d=\"M4 10v8c0 1.3.8 2 2 2h12c1.2 0 2-.7 2-2v-8M12 3v12m-5-7 5-5 5 5\"/>","Sun":"<circle cx=\"12\" cy=\"12\" r=\"4\"/><path d=\"M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5\"/>","FolderNew":"<path d=\"M3 19V6a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v3M3 19a1.5 1.5 0 0 0 1.5 1.5H12M3 9h18m-3 5v8m-4-4h8\"/>","FolderRead":"<path d=\"M21 13v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h5l2 2h3M3 9h9m1 3 2 2 7-8\"/>","Bell":"<path d=\"M18 10a6 6 0 0 0-12 0c0 3-1 5-2 7h16c-1-2-2-4-2-7M10 20q2 3 4 0M12 2v2\"/>","BellOff":"<path d=\"M4 4l16 16M6.5 8C6 10 6 14 4 17h12m3-3c-1-2-1-3-1-4a6 6 0 0 0-8-5.7M10 20q2 3 4 0M12 2v2\"/>","Link":"<path d=\"M10 14a5 5 0 0 1 0-7l3-3a5 5 0 0 1 7 7l-2 2M14 10a5 5 0 0 1 0 7l-3 3a5 5 0 0 1-7-7l2-2\"/>","Order":"<path d=\"M3 6h13M3 12h9M3 18h6M19 11v9m-3-3 3 3 3-3\"/>","Grip":"<path d=\"M4 7h16M4 12h16M4 17h16\"/>","Zap":"<path fill=\"currentColor\" stroke-width=\"1.4\" d=\"M13.5 2 4 14h7l-1 8 10-13h-7z\"/>","CallHandset":"<path fill=\"currentColor\" stroke=\"none\" d=\"M2.08 6.35c0-1.85 1.08-3.34 2.97-4.34 1.22-.65 2.2-.34 2.92.86l2 3.47c.55.98.43 1.77-.35 2.56l-1.35 1.42c-.35.38-.37.77-.1 1.23a13.3 13.3 0 0 0 4.28 4.28c.46.27.85.25 1.23-.1l1.42-1.35c.79-.78 1.58-.9 2.56-.35l3.47 2c1.2.72 1.51 1.7.86 2.92-1 1.89-2.49 2.97-4.34 2.97-3.03 0-6.74-2.42-10.12-5.8C4.15 12.74 2.08 9.38 2.08 6.35Z\"/>","CallCamera":"<path fill=\"currentColor\" stroke=\"none\" d=\"M1.25 9.85c0-3.21 1.31-4.55 4.56-4.55h5.11c3.22 0 4.55 1.34 4.55 4.55v4.3c0 3.23-1.33 4.55-4.55 4.55H5.81c-3.25 0-4.56-1.32-4.56-4.55zM17.08 9.48l3.56-2.85c1.07-.86 2.14-.51 2.14.94v8.86c0 1.45-1.07 1.8-2.14.94l-3.56-2.85z\"/>","ComposeBubble":"<path fill=\"currentColor\" stroke=\"none\" d=\"M12 2.82C5.97 2.82 1.46 6.65 1.46 11.57c0 2.83 1.56 5.34 4 6.93-.21 1-.85 2.12-1.63 3.02-.39.46-.18.89.43.83 2.16-.21 4.15-1.21 5.49-2.2.72.12 1.48.18 2.25.18 6.03 0 10.54-3.84 10.54-8.76S18.03 2.82 12 2.82Z\"/>","ActionSearch":"<circle cx=\"10.6\" cy=\"10.55\" r=\"7.5\" stroke-width=\"2.16\"/><path d=\"m16.1 16.05 5.15 5.15\" stroke-width=\"2.55\"/>","ActionMore":"<circle cx=\"4.8\" cy=\"12\" r=\"2\" fill=\"currentColor\" stroke=\"none\"/><circle cx=\"12\" cy=\"12\" r=\"2\" fill=\"currentColor\" stroke=\"none\"/><circle cx=\"19.2\" cy=\"12\" r=\"2\" fill=\"currentColor\" stroke=\"none\"/>","InviteMail":"<rect x=\"1.5\" y=\"4.25\" width=\"21\" height=\"15.5\" rx=\"3.8\" stroke-width=\"2.2\"/><path d=\"m3 6 7.3 5.6q1.7 1.3 3.4 0L21 6\" stroke-width=\"2.2\"/>"};
// Фокус внутри теневого корня документ не называет — спрашиваем у корня.
let SHADOW=null
const focusedNode=()=>SHADOW?SHADOW.activeElement:document.activeElement

// Двадцатая доля секунды тишины. Ею будят проигрыватель в самом нажатии, пока запись ещё едет
// с сервера: позже телефон не даст начать звук без нажатия.
const HUSH=(()=>{
 const n=400,b=new Uint8Array(44+n),v=new DataView(b.buffer)
 const put=(at,s)=>{for(let i=0;i<s.length;i++)b[at+i]=s.charCodeAt(i)}
 put(0,'RIFF');v.setUint32(4,36+n,true);put(8,'WAVEfmt ');v.setUint32(16,16,true)
 v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,8000,true);v.setUint32(28,8000,true)
 v.setUint16(32,1,true);v.setUint16(34,8,true);put(36,'data');v.setUint32(40,n,true)
 b.fill(128,44)
 let s='';for(const x of b)s+=String.fromCharCode(x)
 return 'data:audio/wav;base64,'+btoa(s)
})()
function wakePlayer(){
 const a=new Audio()
 a.src=HUSH
 a.play().catch(()=>{})
 return a
}

async function copyOut(text){
 try{await navigator.clipboard.writeText(text);return}catch{}
 const t=document.createElement('textarea')
 t.value=text;t.readOnly=true;t.style.cssText='position:fixed;left:0;top:0;width:1px;height:1px;opacity:0'
 document.body.append(t);t.select()
 let ok=false
 try{t.setSelectionRange(0,text.length);ok=document.execCommand('copy')}catch{}
 t.remove()
 if(!ok)throw Error('Не удалось скопировать')
}

// Ссылка на скачивание в телеграме на телефоне молчит: файл отдаёт системный лист.
async function saveOut(url,f){
 const blob=await (await fetch(url)).blob()
 const file=new File([blob],f.name,{type:f.mime||blob.type})
 let can=false
 try{can=!!navigator.canShare&&navigator.canShare({files:[file]})}catch{}
 if(can){
  const from=performance.now()
  try{await navigator.share({files:[file],title:f.name});return}
  catch(e){
   if(e.name==='AbortError')return   // лист закрыли сами
   // Лист открывается только сразу после нажатия. Файл ехал долго — теперь он уже здесь.
   if(e.name==='NotAllowedError'){if(performance.now()-from<400)throw Error('Файл готов. Нажмите ещё раз');return}
  }
 }
 const a=document.createElement('a')
 a.href=url;a.download=f.name;a.rel='noopener'
 document.body.append(a);a.click();a.remove()
}

function openOut(url){
 try{if(window.Telegram?.WebApp?.openLink){window.Telegram.WebApp.openLink(url);return}}catch{}
 window.open(url,'_blank','noopener')
}

// Избранное и быстрый вызов — у STAR: и у старших, и у владельца.
const isBoss=role=>role==='star'||role==='owner'

// Знаки тем чата — рисунком, а не эмодзи.
const skyIcon=d=>'<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+d+'</svg>'
const SKY={
 glow:skyIcon('<path d="M12 3l1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3z"/>'),
 tree:skyIcon('<path d="M12 3 7 10h2.4L5 16.5h14L14.6 10H17zM12 16.5V21"/>'),
 snow:skyIcon('<path d="M12 2.5v19M3.8 7.2l16.4 9.6M3.8 16.8l16.4-9.6M9.3 4.4 12 7l2.7-2.6M9.3 19.6 12 17l2.7 2.6"/>'),
 gem:skyIcon('<path d="M6.5 4h11L21 9.5 12 20.5 3 9.5zM3 9.5h18M9.5 4 8 9.5l4 11 4-11L14.5 4"/>'),
 waves:skyIcon('<path d="M2.5 7c1.6 0 1.6 1.4 3.2 1.4S7.300 7 8.900 7s1.6 1.4 3.100 1.400S13.500 7 15.100 7s1.600 1.400 3.200 1.400S19.900 7 21.500 7M2.500 12c1.600 0 1.600 1.400 3.200 1.400S7.300 12 8.900 12s1.600 1.400 3.100 1.400 1.500-1.400 3.100-1.400 1.600 1.400 3.200 1.400S19.900 12 21.500 12M2.500 17c1.600 0 1.600 1.400 3.200 1.400S7.300 17 8.900 17s1.600 1.400 3.100 1.400 1.500-1.400 3.100-1.400 1.600 1.400 3.200 1.400S19.900 17 21.500 17"/>'),
 heart:skyIcon('<path d="M12 20.300 4.600 13.100a4.700 4.700 0 0 1 0-6.700 4.800 4.800 0 0 1 6.800 0l.6.600.6-.600a4.800 4.800 0 0 1 6.800 0 4.700 4.700 0 0 1 0 6.700z"/>'),
 orbit:skyIcon('<circle cx="12" cy="12" r="5"/><path d="M7.500 9.700C4.400 11.600 2.400 13.600 2.900 14.700c.8 1.800 7.300.6 12.400-2.100S22 6.900 21.100 5.300c-.6-1-3-.8-5.900.1"/>')
}

// The transport lives at the messenger level. Rows and library views only mirror it.
function wirePlayback({root,signal,service,get,groupName,duration,canPlay,haptic,announce,jump,finished,queue,gap,bottom}){
 const bar=document.createElement('div')
 bar.className='playBar'
 bar.hidden=true
 bar.setAttribute('role','region')
 bar.setAttribute('aria-label','Воспроизведение')
 const glyph=d=>'<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="'+d+'"/></svg>'
 const start=glyph('M5.5 4.8Q5.5 2 8 3.4L20 10.6Q22.2 12 20 13.4L8 20.6Q5.5 22 5.5 19.2Z')
 const pause=glyph('M5 5a2 2 0 0 1 2-2h1.2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zm8.8 0a2 2 0 0 1 2-2H17a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-1.2a2 2 0 0 1-2-2z')
 const skip=glyph('M4 5q0-2 2-1l10 6.8V5a1.65 1.65 0 0 1 3.3 0v14a1.65 1.65 0 0 1-3.3 0v-5.8L6 20q-2 1-2-1Z')
 const button=(name,label,body)=>'<button type="button" class="pb'+name+'" aria-label="'+label+'">'+body+'</button>'
 const presets=[.5,1,1.5,2]
 bar.innerHTML='<div class="pbRow glass"><div class="pbTransport">'+button('Prev','Предыдущий трек',skip)+
   button('Toggle','Воспроизвести',start+pause)+button('Next','Следующий трек',skip)+'</div>'+
   button('Info','Перейти к сообщению','<span class="pbThumb" hidden></span><span class="pbCaption"><strong></strong><span class="pbKind"></span></span>')+
   '<div class="pbActions">'+button('Rate','Скорость воспроизведения','<span>1×</span>')+button('Close','Закрыть плеер','<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.33" aria-hidden="true"><path d="M1 1l10 10M11 1 1 11"/></svg>')+'</div></div>'+
   '<div class="pbTrack"><div class="pbLine"></div></div><input class="pbSeek" aria-label="Перемотка" type="range" min="0" max="1000" value="0">'+
   '<div class="pbOptions" role="group" aria-label="Скорость воспроизведения" hidden><label class="glass"><output></output><input type="range" min="2" max="25" value="10" aria-label="Скорость воспроизведения"></label><div class="glass">'+
   presets.map(n=>'<button type="button" value="'+n+'">'+(n===1?'Обычная':n+'×')+'</button>').join('')+'</div></div>'
 root.prepend(bar)
 const $=s=>bar.querySelector(s)
 const toggle=$('.pbToggle'),seek=$('.pbSeek'),rate=$('.pbRate'),thumb=$('.pbThumb'),info=$('.pbInfo')
 const menu=$('.pbOptions'),slider=$('.pbOptions input'),progress=$('.pbLine'),listeners=new Set()
 let item=null,speed=1,generation=0,hold,held=false,scrubbing=false
 const emit=()=>{for(const fn of listeners)fn(item)}
 const total=()=>Number.isFinite(item.media.duration)&&item.media.duration>0?item.media.duration:item.file.duration||0
 const mediaKind=f=>f.voice?'Голосовое сообщение':f.round?'Видеосообщение':f.mime.startsWith('video/')?'Видео':'Музыка'
 function options(open){
   clearTimeout(hold)
   menu.hidden=!open
   rate.setAttribute('aria-expanded',String(open))
 }
 function draw(){
   if(!item)return
   const {media}=item,playing=!media.paused&&!media.ended
   bar.classList.toggle('playing',playing)
   toggle.classList.toggle('on',playing)
   if(toggle.getAttribute('aria-pressed')!==String(playing)){
     toggle.setAttribute('aria-pressed',String(playing))
     toggle.setAttribute('aria-label',playing?'Пауза':'Воспроизвести')
   }
   const end=total(),time=media.currentTime||0
   if(!scrubbing)seek.value=end?1000*time/end:0
   const shown=scrubbing?end*seek.value/1000:time
   const stamp=duration(shown)+' из '+duration(Math.ceil(end))
   seek.setAttribute('aria-valuetext',stamp)
   progress.style.transform='scaleX('+seek.value/1000+')'
   const line=$('.pbKind')
   const text=scrubbing?stamp:item.secondary
   if(line.textContent!==text)line.textContent=text
   const label=media.playbackRate+'×'
   if($('.pbRate span').textContent!==label||!rate.hasAttribute('title')){
     $('.pbRate span').textContent=label
     rate.classList.toggle('fractional',!Number.isInteger(media.playbackRate))
     rate.title='Скорость '+label+' · Удерживайте для настройки'
     rate.setAttribute('aria-label',rate.title)
     $('output').textContent=label
     slider.value=media.playbackRate*10
     menu.style.setProperty('--played',(slider.value-slider.min)*100/(slider.max-slider.min)+'%')
     slider.setAttribute('aria-valuetext',label)
     for(const b of menu.querySelectorAll('button'))b.setAttribute('aria-pressed',String(+b.value===media.playbackRate))
   }
   bar.classList.toggle('waiting',!media.paused&&media.readyState<3)
   emit()
 }
 function setSpeed(n){
   if(!item)return
   try{item.media.playbackRate=n}catch{return announce('Эта скорость недоступна')}
   if(!item.music)speed=n
   draw()
 }
 function cycle(){
   if(!item)return
   const n=item.media.playbackRate
   setSpeed(n<1?1:n<1.5?1.5:n<2?2:1)
   haptic()
 }
 function stop(){
   generation++
   const prev=item
   if(!prev)return
   item=null
   prev.events.abort()
   scrubbing=false
   options(false)
   bar.hidden=true
   const {media}=prev
   media.pause()
   if(media.readyState)media.currentTime=0
   media.playbackRate=1
   finished(prev)
   if(prev.owned){
     const url=media.src
     media.removeAttribute('src');media.load()
     if(url.startsWith('blob:'))URL.revokeObjectURL(url)
   }
   thumb.hidden=true
   thumb.replaceChildren()
   emit()
 }
 function error(active){
   if(active!==item)return
   stop()
   announce('Не удалось воспроизвести файл')
 }
 async function resume(active){
   if(!active||active!==item||!canPlay())return
   try{await active.media.play()}catch(e){if(e.name!=='AbortError')error(active)}
 }
 function setTime(fraction){
   if(!item)return
   const current=item
   const apply=()=>{
     if(item!==current)return
     if(total())current.media.currentTime=total()*Math.max(0,Math.min(1,fraction))
     draw()
   }
   if(current.media.readyState)apply()
   else current.media.addEventListener('loadedmetadata',apply,{once:true,signal:current.events.signal})
 }
 function startItem(room,m,media,owned){
   const file=m.file,music=!file.voice&&file.mime.startsWith('audio/')
   const author=get(m.author).name,kind=mediaKind(file)
   const name=music?file.name.replace(/\.[^.]+$/,''):author
   const secondary=music?author:((file.voice||file.round)&&groupName(room))||kind
   const active=item={room,id:m.id,file,media,owned,music,secondary,events:new AbortController()}
   // Round videos already have a scrubber on their circumference.
   seek.hidden=$('.pbTrack').hidden=!!file.round
   $('.pbCaption strong').textContent=name
   info.setAttribute('aria-label',name+', '+secondary+'. Перейти к сообщению')
   const playlist=music?queue(room,m.id):[]
   const i=playlist.findIndex(x=>x.id===m.id)
   $('.pbPrev').hidden=$('.pbNext').hidden=i<0||playlist.length<2
   $('.pbPrev').disabled=i<=0
   $('.pbNext').disabled=i<0||i===playlist.length-1
   media.playbackRate=music?1:speed
   const on=(key,fn)=>media.addEventListener(key,fn,{signal:active.events.signal})
   for(const event of ['playing','play','pause','timeupdate','loadedmetadata','durationchange','ratechange','waiting','seeked'])on(event,draw)
   const complete=()=>{if(item===active&&!skipBy(1))stop()}
   on('ended',complete)
   // Some inline players report the final position and pause before dispatching ended.
   if(file.round){
     media.loop=false
     const atEnd=()=>{
       if(!media.seeking&&(media.ended||media.paused&&media.duration>0&&media.currentTime>=media.duration))complete()
     }
     on('timeupdate',atEnd)
     on('pause',atEnd)
     on('seeked',atEnd)
   }
   on('error',()=>error(active))
   const follow=gap()<12
   bar.hidden=false
   if(follow)bottom()
   draw()
   return active
 }
 function skipBy(step){
   if(!item?.music)return false
   const list=queue(item.room,item.id),i=list.findIndex(m=>m.id===item.id)
   if(i<0||!list[i+step])return false
   audio(item.room,list[i+step])
   return true
 }
 async function audio(room,m,fraction){
   if(!m?.file||m.deleted||!canPlay(room,m))return
   if(item?.room===room&&item.id===m.id&&item.file.id===m.file.id){
     if(fraction!=null)setTime(fraction)
     if(item.media.paused)return resume(item)
     if(fraction==null)item.media.pause()
     return
   }
   stop()
   const key=generation,woken=wakePlayer()
   let data
   try{data=await service.blob(m.file)}catch{
     woken.pause()
     if(key===generation)announce('Не удалось загрузить аудио')
     return
   }
   if(key!==generation||!canPlay(room,m)){woken.pause();return}
   if(typeof data==='string'&&!/^data:audio\//i.test(data)){woken.pause();return announce('Файл недоступен')}
   woken.pause()
   const media=woken
   media.src=typeof data==='string'?data:URL.createObjectURL(data)
   const active=startItem(room,m,media,true)
   media.defaultPlaybackRate=media.playbackRate
   if(fraction!=null)setTime(fraction)
   await resume(active)
 }
 function video(room,m,media){
   if(!m?.file||m.deleted||!canPlay(room,m)){media.pause();return}
   if(item?.media===media)return
   stop()
   startItem(room,m,media,false)
 }
 // Move the existing decoder, including its cursor and object URL, between surfaces.
 function move(media,target){
   if(item?.media!==media)return
   const running=!media.paused
   if(target){
     target.replaceWith(media)
     thumb.hidden=true
     item.owned=false
   }else{
     media.controls=false
     thumb.hidden=false
     thumb.replaceChildren(media)
     item.owned=true
   }
   if(running)resume(item)
 }
 toggle.onclick=()=>{if(item?.media.paused)resume(item);else item?.media.pause()}
 $('.pbClose').onclick=stop
 $('.pbPrev').onclick=()=>skipBy(-1)
 $('.pbNext').onclick=()=>skipBy(1)
 info.onclick=()=>{if(item)jump(item.room,item.id)}
 seek.oninput=()=>setTime(seek.value/1000)
 seek.onpointerdown=e=>{scrubbing=true;seek.setPointerCapture(e.pointerId)}
 seek.onlostpointercapture=()=>{scrubbing=false;draw()}
 rate.onpointerdown=e=>{
   if(e.button!==0)return
   held=false
   hold=setTimeout(()=>{held=true;haptic();options(true)},420)
 }
 rate.onpointerleave=rate.onpointercancel=rate.onpointerup=()=>clearTimeout(hold)
 rate.oncontextmenu=e=>{e.preventDefault();held=true;options(true)}
 rate.onclick=e=>{
   if(held&&e.detail){held=false;return}
   if(!menu.hidden)options(false)
   else cycle()
 }
 rate.onkeydown=e=>{if(e.key==='ArrowDown'){e.preventDefault();options(true);slider.focus()}}
 slider.oninput=()=>setSpeed(+slider.value/10)
 menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);options(false)}}
 root.addEventListener('pointerdown',e=>{if(!menu.hidden&&!menu.contains(e.target)&&!rate.contains(e.target))options(false)},{capture:true,signal})
 root.addEventListener('keydown',e=>{
   if(!menu.hidden&&e.key==='Escape'){e.preventDefault();e.stopPropagation();options(false);rate.focus()}
 },{capture:true,signal})
 signal.addEventListener('abort',()=>{stop();listeners.clear();bar.remove()},{once:true})
 return {stop,cycle,audio,video,current:()=>item,listen(fn){listeners.add(fn);return ()=>listeners.delete(fn)},
   detach:media=>move(media,null),attach:move}
}

// One ephemeral session per mount. Message drafts, filenames and audio never enter a pulse.
function wirePresence({service,signal,uid}){
  if(service.demo||signal.aborted){
    const skip=()=>{}
    return {start:skip,enter:skip,typing:skip,recording:skip,idle:skip}
  }
  const session=uid()
  let started=false,online=false,room=null,activity=null
  let beat,quiet,typedAt=0,busy=false,pending=null,last=''

  // Only one write in flight. If the state changes several times during a slow
  // request, publish only the newest one when the previous write has settled.
  async function flush(){
    if(busy||!pending)return
    const {body,key,force}=pending
    pending=null
    if(!force&&key===last)return
    busy=true
    try{
      await service.act(body)
      last=key
    }catch{
      // Best effort. An offline device must not interrupt typing or sending.
      last=''
    }finally{
      busy=false
      if(pending)flush()
    }
  }
  function publish(force=false){
    clearTimeout(beat)
    beat=null
    if(!started)return
    const target=online&&activity?room:null
    const body={op:'presence',session,online,activity:target?activity:null,room:target}
    pending={body,key:JSON.stringify([online,target,body.activity]),force}
    flush()
    if(activity==='typing')typedAt=Date.now()
    else if(online)beat=setTimeout(()=>publish(true),activity?3500:16000)
  }
  function appear(visible){
    const next=visible&&started&&!signal.aborted
    if(next===online)return
    online=next
    activity=null
    clearTimeout(quiet)
    publish()
  }
  function idle(){
    clearTimeout(quiet)
    if(!activity)return
    activity=null
    publish()
  }
  function typing(hasText){
    if(!online||!room||activity==='recording')return
    if(!hasText){idle();return}
    if(activity!=='typing'){activity='typing';publish()}
    else if(!beat)beat=setTimeout(()=>publish(true),Math.max(0,typedAt+3500-Date.now()))
    clearTimeout(quiet)
    quiet=setTimeout(idle,4000)
  }
  function recording(active){
    if(!active){if(activity==='recording')idle();return}
    if(!online||!room||activity==='recording')return
    clearTimeout(quiet)
    activity='recording'
    publish()
  }
  function enter(rid){
    if(room===rid)return
    room=rid||null
    idle()
  }
  function start(){
    if(started||signal.aborted)return
    started=true
    const show=()=>appear(!document.hidden)
    document.addEventListener('visibilitychange',show,{signal})
    window.addEventListener('pagehide',()=>appear(false),{signal})
    window.addEventListener('pageshow',show,{signal})
    signal.addEventListener('abort',()=>appear(false),{once:true})
    show()
  }
  return {start,enter,typing,recording,idle}
}

// Match the support chat's moving edge, particle timing and trajectories.
// Only a removed bubble is used. No screenshots, canvas readbacks or DOM serialization.
function wireDissolve({root,signal,reduced}){
 let cancel
 function stop(){cancel?.()}
 signal.addEventListener('abort',stop,{once:true})
 const rnd=Math.random
 function prepare(layer,lift,budget){
   const box=lift.getBoundingClientRect(),frame=layer.getBoundingClientRect()
   const w=lift.offsetWidth,h=lift.offsetHeight
   if(!w||!h||!box.width||!box.height||w*h>480000)return
   const sx=w/box.width,sy=h/box.height
   const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{alpha:true})
   if(!ctx)return
   const pad=105,dx=w+pad+32,dy=h+pad+36
   const dpr=Math.min(2,window.devicePixelRatio||1,Math.sqrt(980000/(dx*dy)))
   canvas.width=Math.ceil(dx*dpr);canvas.height=Math.ceil(dy*dpr)
   canvas.className='messageDust'
   Object.assign(canvas.style,{width:dx+'px',height:dy+'px',left:((box.left-frame.left)*sx-pad)+'px',top:((box.top-frame.top)*sy-pad)+'px'})
   ctx.scale(dpr,dpr)
   ctx.translate(pad,pad)
   const local=r=>({x:(r.left-box.left)*sx,y:(r.top-box.top)*sy,w:r.width*sx,h:r.height*sy})
   const images=Array.from(lift.querySelectorAll('img')).filter(el=>el.complete&&el.naturalWidth&&el.offsetWidth&&el.offsetHeight).map(el=>{
     const area=local(el.getBoundingClientRect())
     const ratio=Math.min(el.naturalWidth/area.w,el.naturalHeight/area.h)
     return {...area,el,ratio}
   })
   // Approximate the ink by its line boxes. Bright grains stay near actual type and wave bars.
   const ink=[]
   for(const node of lift.querySelectorAll('.words,.quote span,.peaks i,.transcript,time,.play,.letters,.reactions')){
     if(ink.length>=96)break
     for(const r of node.getClientRects()){
       if(r.top<box.bottom&&r.width&&r.height)ink.push(local(r))
       if(ink.length>=96)break
     }
   }
   const within=(x,y,r)=>x>=r.x&&y>=r.y&&x<r.x+r.w&&y<r.y+r.h
   const style=getComputedStyle(lift)
   const start=style.getPropertyValue('--tStart').trim()||'#7853f0'
   const end=style.getPropertyValue('--tEnd').trim()||'#4a66f4'
   const colors=[start,end,style.getPropertyValue('--tGlow').trim()||start,'#fff','#ffffffdf']
   const bands=Math.max(16,Math.min(72,Math.round(h/3.3)))
   const ys=Array.from({length:bands+1},(_,i)=>i*h/bands)
   const jag=ys.map((y,i)=>Math.sin(i*1.7)*2.4+8*(rnd()-.5)+6*Math.sin(y*.075)+(y/h-.55)*17)
   const count=Math.floor(Math.min(budget,Math.max(590,Math.min(2450,w*h/7.2))))
   const points=[]
   for(let i=0;i<count;i++){
     const x=rnd()*w,y=rnd()*h,r=x>w/2&&y>h/2?6:18
     if(Math.hypot(Math.max(0,r-Math.min(x,w-x)),Math.max(0,r-Math.min(y,h-y)))>r)continue
     const image=images.find(a=>within(x,y,a))
     const bright=rnd()<(ink.some(a=>within(x,y,a)) ? .38 : .055)
     const grain={
       x,y,sz:.75+rnd()**2*2.55,alpha:.66+rnd()*.34,
       birth:Math.max(0,(w+22+jag[Math.round(y*bands/h)]-x)/(w+44)*373+rnd()*26-12),
       life:285+rnd()*195,
       u:14-rnd()*91,v:12-rnd()*99,
       bow:Math.sin(y*.043)*18+rnd()*18-8,
       color:colors[bright?3+Math.floor(rnd()*2):Math.floor(rnd()*3)]
     }
     if(image){
       grain.el=image.el
       grain.ix=grain.el.naturalWidth/2+(x-image.x-image.w/2)*image.ratio
       grain.iy=grain.el.naturalHeight/2+(y-image.y-image.h/2)*image.ratio
       grain.crop=Math.max(1,image.ratio*grain.sz)
     }
     points.push(grain)
   }
   layer.append(canvas)
   // Fade a narrow band behind the irregular edge. Keep the trim on the outer layer.
   const bubble=lift.querySelector('.bub')
   if(bubble){
     const mask='linear-gradient(to right,#000 calc(50% - 22px),transparent calc(50% + 12px))'
     Object.assign(bubble.style,{maskImage:mask,maskSize:'200% 100%',maskRepeat:'no-repeat',maskPosition:'20px 0'})
   }
   return elapsed=>{
     ctx.clearRect(-pad,-pad,dx,dy)
     const edge=w+22-(w+44)*elapsed/373
     if(elapsed<375){
       if(bubble)bubble.style.maskPosition=(edge-w)+'px 0'
       let polygon='polygon(0 0'
       for(let i=0;i<=bands;i++){
         const x=Math.max(0,Math.min(w+1,edge+jag[i]+Math.sin(i*13+elapsed*.095)*2.3))
         polygon+=','+x.toFixed(1)+'px '+ys[i].toFixed(1)+'px'
       }
       lift.style.clipPath=polygon+',0 100%)'
     }else lift.style.visibility='hidden'
     for(const p of points){
       const t=(elapsed-p.birth)/p.life
       if(t<0||t>=1)continue
       const curve=t*(1-t)
       const x=p.x+p.u*t+p.bow*curve*2.8,y=p.y+p.v*t-55*curve
       const size=p.sz*(1-t*t)
       ctx.globalAlpha=p.alpha*(1-t)*(1+t*.4)
       if(p.el){
         ctx.drawImage(p.el,p.ix,p.iy,p.crop,p.crop,x,y,size,size)
       }else{
         ctx.fillStyle=p.color
         ctx.fillRect(x,y,size,size)
       }
     }
   }
 }

 // Keep references to visible rows until the service replaces them. If a
 // request fails, nothing in the current layout has been touched.
 function capture(feed,ids){
   stop()
   if(!feed||reduced()||document.hidden)return
   const frame=feed.getBoundingClientRect(),items=new Map(),tops=new Map(),selected=new Set(ids)
   for(const date of feed.querySelectorAll('.day'))tops.set(date.textContent,date.getBoundingClientRect().top)
   for(const line of feed.querySelectorAll('.line[data-mid]')){
     const rect=line.getBoundingClientRect(),mid=Number(line.dataset.mid)
     if(rect.bottom<frame.top||rect.top>frame.bottom)continue
     if(!selected.has(mid)){tops.set(mid,rect.top);continue}
     const bub=line.querySelector('.bub')
     if(bub)items.set(mid,{bub,rect:bub.getBoundingClientRect(),tail:line.classList.contains('tail')})
   }
   if(items.size)return {items,tops,feed,frame}
 }
 function play(snapshot){
   if(!snapshot||reduced()||document.hidden||signal.aborted)return
   const {items,tops,feed,frame}=snapshot,room=feed.parentElement
   if(!room||!feed.isConnected)return
   const layer=document.createElement('div'),box=room.getBoundingClientRect()
   layer.className='dissolveLayer'
   layer.inert=true
   layer.setAttribute('aria-hidden','true')
   Object.assign(layer.style,{left:frame.left-box.left+'px',top:frame.top-box.top+'px',width:frame.width+'px',height:frame.height+'px'})
   const effects=[],draws=[],events=new AbortController(),scroll=feed.scrollTop
   let raf,timer
   const cleanup=cancel=()=>{
     if(cancel!==cleanup)return
     cancel=null
     events.abort();cancelAnimationFrame(raf);clearTimeout(timer)
     effects.forEach(a=>a.cancel())
     layer.remove()
   }
   const opts={passive:true,signal:events.signal}
   const ease='cubic-bezier(.21,.81,.26,1)'
   try{
     room.append(layer)
     const rows=feed.querySelectorAll('.line[data-mid],.day')
     // The new feed already has its final geometry. Dissolve only the detached
     // originals and slide surviving messages and date labels into the gap.
     for(const saved of items.values()){
       if(saved.bub.isConnected)continue
       const {rect,bub,tail}=saved
       const lift=document.createElement('div')
       lift.className='dustSource self'+(tail?' tail':'')
       Object.assign(lift.style,{left:rect.left-frame.left+'px',top:rect.top-frame.top+'px',width:rect.width+'px',height:rect.height+'px'})
       bub.querySelector('.bubbleActions')?.remove()
       for(const el of bub.querySelectorAll('[data-action],[data-seek],[data-img]')){
         for(const name of ['action','seek','img'])delete el.dataset[name]
       }
       lift.append(bub);layer.append(lift)
       const draw=prepare(layer,lift,Math.floor(5600/items.size))
       if(draw)draws.push(draw)
       else effects.push(lift.animate([{opacity:1},{opacity:0}],{duration:245,fill:'forwards'}))
     }
     if(!layer.childElementCount)return cleanup()
     const blank=feed.querySelector('.blank')
     if(blank)effects.push(blank.animate([{opacity:0},{opacity:1}],{duration:200,delay:355,fill:'backwards',easing:ease}))
     for(const line of rows){
       const prev=tops.get(line.dataset.mid?Number(line.dataset.mid):line.textContent)
       if(prev===undefined)continue
       const delta=prev-line.getBoundingClientRect().top
       if(Math.abs(delta)>.5)effects.push(line.animate([{transform:'translateY('+delta+'px)'},{transform:'none'}],
         {duration:354,delay:254,fill:'backwards',easing:ease}))
     }
     window.addEventListener('resize',cleanup,opts)
     document.addEventListener('visibilitychange',cleanup,opts)
     window.addEventListener('pagehide',cleanup,opts)
     root.addEventListener('pointerdown',cleanup,opts)
     feed.addEventListener('scroll',()=>{if(feed.scrollTop!==scroll)cleanup()},opts)
     matchMedia('(prefers-reduced-motion: reduce)').addEventListener?.('change',cleanup,opts)
     const start=performance.now()+34
     const tick=now=>{
       if(!layer.isConnected||now-start>875||document.hidden)return cleanup()
       if(now>=start)try{for(const draw of draws)draw(now-start)}catch{return cleanup()}
       raf=requestAnimationFrame(tick)
     }
     raf=requestAnimationFrame(tick)
     timer=setTimeout(cleanup,1060)
   }catch{cleanup()}
 }
 return {capture,play,stop}
}

// One gesture at a time. Bind once per mount so swapping rooms never stacks listeners.
function wireChatGestures({root,signal,icon,reduced,rails,pager,allowReply,allowBack,reply,stopEntry,showList,options,heart,closePanel}){
 let drag=null,tap=null,suppress=false,coast=0,settle=0,finishing=null,wheelBlock=0,verticalUntil=0
 const listen=(el,name,fn,opts={})=>el.addEventListener(name,fn,{...opts,signal})
 const clearTap=()=>{clearTimeout(tap?.timer);tap=null}
 const stopScroll=()=>{cancelAnimationFrame(coast);coast=0}
 const translate=(node,x,y=0)=>{node.style.transform='translate3d('+x+'px,'+y+'px,0)'}
 const clamp=(n,max)=>Math.max(0,Math.min(n,max))
 function bubbleAt(node){
   return node.closest('input,textarea,button:not(.media,.roundNote),a,audio,video,[contenteditable]')?null:node.closest('.bub')
 }
 function sameTap(e,b){
   return tap&&b&&b.closest('[data-mid]').dataset.mid===tap.key&&
    Math.hypot(e.clientX-tap.x,e.clientY-tap.y)<36&&performance.now()-tap.at<320
 }
 function clicked(e,single){
   const b=bubbleAt(e.target)
   if(!b||!e.detail)return single()
   const row=b.closest('[data-mid]'),key=row.dataset.mid
   if(sameTap(e,b)){
     clearTap()
     heart(+key)
     return
   }
   clearTap()
   tap={key,x:e.clientX,y:e.clientY,at:performance.now(),timer:setTimeout(()=>{
     tap=null
     if(root.contains(b))single()
   },305)}
 }
 function inspect(e){
   const el=e.target
   if(el.closest('.fdLayer,.chatKinds,.themeStage,.profileScreen,.callMount,.roundDial,input,textarea,a,video,audio,[contenteditable],.mic,.recordArea'))return
   const shelf=el.closest('.inbox>.invShelf')
   const feed=el.closest('.feed'),scroll=shelf?shelf.parentElement.querySelector('.rows'):el.closest('.scroll'),panel=el.closest('.panelTop')&&!el.closest('button')&&el.closest('.panel')
   if(!scroll&&!panel)return
   const b=feed&&bubbleAt(el)
   const edge=feed&&e.clientX-feed.getBoundingClientRect().left<=25
   const plain=feed&&!el.closest('.bub,.miniav,button,.reactions')
   const chat=el.closest('.chatRow[data-action^="room:"]')
   const inbox=scroll?.matches('.inbox>.rows')&&!el.closest('.swActions,.swipeRow[data-open]')
   return {scroll,panel,b,edge,plain,chat,inbox,onArchive:!!el.closest('.archiveSlot'),mid:b&&+b.closest('[data-mid]').dataset.mid}
 }
 function setMode(d,x,y){
   if(Math.max(Math.abs(x),Math.abs(y))<7)return
   clearTimeout(d.timer);clearTap()
   if(Math.abs(x)>1.24*Math.abs(y)){
     if(d.inbox&&pager()?.start(d)){
       d.mode='folder'
     }else if(d.chat&&d.chat.isConnected&&rails.start(d)){
       d.mode='rowActions'
     }else if(x>0&&(d.edge||d.plain)&&allowBack()){
       d.mode='back';d.room=d.scroll.closest('.room');d.layout=d.room.parentElement
       d.width=d.room.clientWidth
       d.layout.classList.add('revealing')
       stopEntry()
     }else if(d.b&&d.b.isConnected&&allowReply(d.mid)){
       d.mode='reply';d.dir=Math.sign(x)
       d.row=d.b.closest('.line')
       d.row.classList.add('tugging')
       const mark=document.createElement('span')
       mark.className='pullCue';mark.setAttribute('aria-hidden','true')
       mark.innerHTML=icon('Reply',18)
       mark.style.left=(d.b.offsetLeft+(x<0?d.b.offsetWidth-36:4))+'px'
       mark.style.top=(Math.min(d.b.offsetHeight/2,Math.max(18,d.startY-d.b.getBoundingClientRect().top))-16)+'px'
       d.row.prepend(mark);d.mark=mark
     }else d.mode='ignore'
   }else if(d.panel&&y>0){
     d.mode='dismiss'
   }else if(d.onArchive){
     d.mode='ignore' // The archive owns vertical drags on its row.
   }else if(d.pointer==='mouse'&&d.scroll){
     d.mode='scroll';d.top=d.scroll.scrollTop
   }else d.mode='ignore'
   if(!d.wheel){
    suppress=true
    if(d.mode!=='ignore'){
      root.classList.add('grabbing')
      try{root.setPointerCapture(d.pid)}catch{}
    }
   }
 }
 function update(d,x,y){
   if(!d.mode)setMode(d,x,y)
   if(!d.mode||d.mode==='ignore')return
   if(d.mode==='folder'){
     pager().move(d,x)
   }else if(d.mode==='rowActions'){
     if(!d.chat.isConnected)return reset()
     rails.move(d,x)
   }else if(d.mode==='scroll'){
     const now=performance.now(),t=now-d.last
     d.scroll.scrollTop=d.top-y
     d.velocity=.55*d.velocity+.45*(y-d.prevY)/Math.max(8,t)
     d.prevY=y;d.last=now
   }else if(d.mode==='dismiss'){
     d.delta=clamp(y,240)
     translate(d.panel,0,d.delta*.82)
     d.panel.style.opacity=String(1-.48*clamp(y/150,1))
   }else if(d.mode==='reply'){
     if(!d.b.isConnected)return reset()
     d.delta=Math.max(0,d.dir*x)
     const distance=Math.min(48,d.delta)+24*(1-Math.exp(-Math.max(0,d.delta-48)/60))
     const p=clamp(d.delta/48,1)
     d.row.style.setProperty('--shift',distance*d.dir+'px')
     d.mark.style.opacity=String(p)
     d.mark.style.transform='scale('+(.62+.38*p)+')'
     d.mark.classList.toggle('ready',d.delta>=48)
   }else if(d.mode==='back'){
     d.delta=clamp(x,d.width)
     translate(d.room,d.delta)
   }
 }
 function momentum(d){
   if(reduced()||performance.now()-d.last>70||Math.abs(d.velocity)<.15)return
   let v=Math.max(-2.2,Math.min(2.2,d.velocity)),last=performance.now()
   const step=now=>{
     const dt=clamp(now-last,36);last=now
     const el=d.scroll
     if(!el.isConnected||Math.abs(v)<.04)return
     const y=el.scrollTop
     el.scrollTop-=v*dt;v*=Math.exp(-dt/145)
     if(y!==el.scrollTop||dt<5)coast=requestAnimationFrame(step)
   }
   coast=requestAnimationFrame(step)
 }
 function cleanup(d){
   if(d.sw)rails.end(d,true)
   if(d.room){
     d.layout.classList.remove('revealing')
     d.room.style.transition='';d.room.style.transform=''
   }
   if(d.row){
     d.row.style.removeProperty('--shift');d.row.classList.remove('tugging')
     d.mark.remove()
   }
   if(d.panel&&d.mode==='dismiss'){d.panel.style.transform='';d.panel.style.opacity='';d.panel.style.transition=''}
 }
 function stopTransition(){
   clearTimeout(settle)
   if(finishing){cleanup(finishing);finishing=null}
 }
 function release(d){
   drag=null
   clearTimeout(d.timer);clearTimeout(d.wheelTimer)
   root.classList.remove('grabbing')
   if(d.pid!=null&&root.hasPointerCapture?.(d.pid))root.releasePointerCapture(d.pid)
 }
 function reset(){
   stopScroll();clearTap();stopTransition();rails.close();pager()?.reset()
   if(drag){const d=drag;release(d);cleanup(d)}
 }
 function finish(d){
   release(d)
   if(d.wheel)wheelBlock=performance.now()+140
   if(d.mode==='folder')return pager().end(d)
   if(d.mode==='rowActions')return rails.end(d)
   if(d.mode==='scroll')return momentum(d)
   if(d.mode==='reply'){
      cleanup(d)
      if(d.delta>=48&&d.b.isConnected&&allowReply(d.mid))reply(d.mid)
      return
   }
   if(d.mode!=='back'&&d.mode!=='dismiss')return
   const back=d.mode==='back'
   const done=back?(d.delta>=Math.min(106,d.width*.26)&&allowBack()):d.delta>=72
   const ms=reduced()?0:done?204:235
   const transition='transform '+ms+'ms cubic-bezier(.15,.83,.26,1)'
   d.committed=done
   finishing=d
   if(back){
     d.room.style.transition=transition
     d.room.style.transform=done?'translate3d(100%,0,0)':'translate3d(0,0,0)'
   }else{
     d.panel.style.transition=transition+', opacity '+ms+'ms ease'
     translate(d.panel,0,done?d.delta+50:0)
     d.panel.style.opacity=done?'0':'1'
   }
   settle=setTimeout(()=>{
     stopTransition()
     if(!done)return
     if(back){if(allowBack()&&d.room.isConnected)showList()}
     else if(d.panel.isConnected)closePanel()
   },ms)
 }
 function down(e){
   // A second touch must not cancel an accepted back swipe or hit the outgoing controls.
   if(finishing?.committed){
     suppress=true
     if(e.cancelable)e.preventDefault()
     e.stopImmediatePropagation()
     return
   }
   suppress=false
   stopScroll();stopTransition();pager()?.reset()
   if(drag){reset();if(!e.isPrimary)return}
   const hit=inspect(e)
   if(!hit||!e.isPrimary||e.button!==0){clearTap();return}
   if(sameTap(e,hit.b))clearTimeout(tap.timer)
   else clearTap()
   const d=drag={...hit,startX:e.clientX,startY:e.clientY,pid:e.pointerId,pointer:e.pointerType,last:performance.now(),prevY:0,velocity:0}
   if(d.b)d.timer=setTimeout(()=>{
     if(drag!==d||!d.b.isConnected)return
     suppress=true;reset();options(d.mid)
   },410)
 }
 function move(e){
   if(!drag||drag.pid!==e.pointerId)return
   if(e.pointerType==='mouse'&&!(e.buttons&1))return reset()
   update(drag,e.clientX-drag.startX,e.clientY-drag.startY)
 }
 function wheel(e){
   stopScroll()
   if(e.ctrlKey||e.metaKey||drag&&!drag.wheel)return
   const unit=e.deltaMode===1?16:e.deltaMode===2?root.clientWidth:1
   const horizontal=e.deltaX||((e.shiftKey&&e.deltaY)||0)
   if(!drag&&(!horizontal||(!e.shiftKey&&Math.abs(horizontal)<Math.abs(e.deltaY)*1.35))){
     if(Math.abs(e.deltaY)>1)verticalUntil=performance.now()+105
     clearTap();return
   }
   if(!drag){
     if(finishing||performance.now()<Math.max(verticalUntil,wheelBlock))return
     const hit=inspect(e)
     if(!hit?.inbox&&!hit?.chat&&(!hit?.scroll?.matches('.feed')||!hit.b&&!(horizontal<0&&(hit.edge||hit.plain))))return
     drag={...hit,wheel:true,total:0,startX:e.clientX,startY:e.clientY}
   }
   if(!horizontal)return
   if(e.cancelable)e.preventDefault()
   const d=drag
   d.total-=horizontal*unit
   update(d,d.total,0)
   if(drag!==d)return
   clearTimeout(d.wheelTimer)
   d.wheelTimer=setTimeout(()=>finish(d),125)
 }
 listen(root,'pointerdown',down,{capture:true})
 listen(window,'pointermove',move,{passive:true})
 listen(window,'pointerup',e=>{if(drag?.pid===e.pointerId)finish(drag)})
 listen(window,'pointercancel',e=>{if(drag?.pid===e.pointerId)reset()})
 listen(root,'lostpointercapture',e=>{if(e.target===root&&drag?.pid===e.pointerId)reset()})
 listen(root,'wheel',wheel,{passive:false})
 // The synthetic mousedown after a long touch would blur the focused menu
 // item, routing Escape to the document body rather than the messenger.
 listen(root,'mousedown',e=>{if(suppress&&e.button===0&&e.cancelable)e.preventDefault()},{capture:true})
 listen(root,'click',e=>{if(suppress&&e.detail){suppress=false;e.preventDefault();e.stopImmediatePropagation()}},{capture:true})
 listen(root,'dragstart',e=>{if(e.target.closest('.feed,.rows'))e.preventDefault()})
 listen(window,'blur',reset)
 listen(window,'resize',reset)
 listen(document,'visibilitychange',reset)
 listen(root,'keydown',e=>{if(e.key==='Escape'&&rails.close())e.stopImmediatePropagation()})
 signal.addEventListener('abort',reset,{once:true})
 return {reset,clicked}
}

// Distances stay in CSS pixels. Only the row under the pointer gets a transform.
function wireRowActions({root,signal,btn,esc,icon,haptic,reduced}){
 let active=null
 function markup(r,content,unread,editing){
   const key=esc(r.id)
   const action=(op,label,glyph,on=false)=>btn('swipe'+op+':'+r.id,label,
     '<span class="swCircle">'+icon(glyph,24)+'</span><span>'+label+'</span>',
     'swAction sw'+op,op==='Delete'?'':'aria-pressed="'+!!on+'"')
   const tray=(edge,items)=>'<div class="swActions '+edge+'" inert aria-hidden="true">'+items+'</div>'
   const left=editing?'':tray('left',
       action('Read',unread?'Прочесть':'Не читал',unread?'ReadChat':'UnreadChat',unread)+
       action('Pin',r.pinnedAt?'Открепить':'Закрепить',r.pinnedAt?'PinOff':'Pin',r.pinnedAt))
   const right=editing?'':tray('right',
       action('Mute',r.muted?'Со звуком':'Без звука',r.muted?'SoundOn':'SoundOff',r.muted)+
       action('Delete','Удалить','Trash2')+
       action('Archive',r.archived?'Вернуть':'В архив',r.archived?'BoxOut':'BoxIn',r.archived))
   return '<div class="swipeRow" data-key="'+key+'">'+left+right+content+'</div>'
 }
 function init(el){
   const row=el.closest('.swipeRow')
   if(!row||!row.querySelector('.swActions'))return null
   const unit=Math.max(54,Math.min(68,row.clientWidth*.17))
   row.style.setProperty('--swSize',unit+'px')
   return {row,el,unit,sides:[...row.querySelectorAll('.swActions')].map(tray=>({tray,buttons:[...tray.children]})),offset:0}
 }
 function paint(a,x,settled=false){
   const {row,el,unit,sides}=a
   const edge=x>0?1:x<0?-1:0,max=unit*(edge===1?2:3)+7
   const travel=Math.abs(x)
   const n=Math.min(travel,max)+Math.min(18,Math.max(0,travel-max)*.15)
   a.offset=edge*n
   const f=Math.min(1,n/46)
   row.classList.toggle('sliding',n>0)
   el.style.transform=n?'translate3d('+a.offset+'px,0,0)':''
   el.style.setProperty('--swFill',String(f))
   el.setAttribute('aria-expanded',String(!!(n&&settled)))
   if(settled&&edge)row.dataset.open=edge===1?'left':'right'
   else delete row.dataset.open
   sides.forEach(({tray,buttons},side)=>{
     const visible=edge===(side===0?1:-1)
     const locked=!visible||!settled
     if(tray.inert!==locked){tray.inert=locked;tray.setAttribute('aria-hidden',String(locked))}
     buttons.forEach((b,i)=>{
       const level=side?buttons.length-i-1:i
       const p=visible?Math.max(0,Math.min(1,(n-4-level*unit)/unit)):0
       const ease=p*p*(3-2*p)
       b.style.transform='translate3d('+((side?1:-1)*10*(1-ease))+'px,0,0) scale('+(0.15+.85*ease)+')'
       b.style.opacity=String(Math.min(1,p*1.9))
     })
   })
 }
 function settle(a,side){
   if(!a)return
   a.row.classList.remove('dragging')
   if(a.row.isConnected){
     paint(a,side>0?a.unit*2+7:side<0?-a.unit*3-7:0,true)
     if(!side)a.el.removeAttribute('aria-expanded')
   }
   if(!side&&a===active)active=null
 }
 function close(){
   if(!active)return false
   settle(active,0);return true
 }
 function start(d){
   if(active?.el!==d.chat)close()
   const a=active||init(d.chat)
   if(!a)return false
   active=d.sw=a
   d.base=a.offset
   a.row.classList.add('dragging')
   return true
 }
 function move(d,x){if(d.sw===active){d.dx=x;paint(d.sw,d.base+x)}}
 function end(d,cancel=false){
   if(!d.sw||active!==d.sw)return
   const a=d.sw,dist=a.offset
   const side=cancel?Math.sign(d.base):Math.abs(dist)<Math.max(36,a.unit*.7)?0:Math.sign(dist)
   if(!cancel&&side&&side!==Math.sign(d.base))haptic()
   settle(a,side)
 }
 function intercept(e){
   if(!active)return false
   if(active.row.contains(e.target)&&e.target.closest('.swAction'))return false
   if(e.target.closest('.swipeRow')===active.row){close();return true}
   close();return false
 }
 root.addEventListener('keydown',e=>{
   const el=e.target.closest('.chatRow[data-action^="room:"]')
   if(!el||!['ArrowLeft','ArrowRight','ContextMenu'].includes(e.key))return
   e.preventDefault();close()
   const a=active=init(el)
   if(!a)return
   settle(a,e.key==='ArrowRight'?1:-1)
   a.row.querySelector('.swActions:not([inert]) button')?.focus({preventScroll:true})
 },{signal})
 root.addEventListener('pointerdown',e=>{if(active&&!active.row.contains(e.target))close()},{capture:true,signal})
 root.addEventListener('scroll',e=>{if(e.target.matches?.('.rows')&&!active?.row.classList.contains('dragging'))close()},{capture:true,signal})
 return {markup,start,move,end,close,intercept,
   reconcile(){
     if(!active||active.row.isConnected)return
     const old=active;active=null
     const el=Array.from(root.querySelectorAll('.swipeRow .chatRow[data-action^="room:"]')).find(el=>el.dataset.rid===old.el.dataset.rid)
     if(!el||!old.row.dataset.open)return
     const a=active=init(el)
     if(a)settle(a,Math.sign(old.offset))
   }
 }
}

function staffMatch(u,q,match){
 const query=String(q??'').trim().normalize('NFC')
 if(!query)return true
 const handle=String(u.username||'').replace(/^@/,'')
 if(query.startsWith('@'))return !!handle&&match(handle,query.slice(1))
 return match(u.name,query)||match(handle,query)||match(u.staffCode,query)
}

// One in-flight confirmation per messenger. Ignore a late write after navigation or another tap.
function wireClipboard({root,signal,allowExternal,announce}){
 let clear
 signal.addEventListener('abort',()=>clear?.(),{once:true})
 return async function copyText(button,value,notify=announce,done){
   if(!value||signal.aborted)return
   clear?.()
   const mark=button.querySelector('.copyGlyph')
   const status=document.createElement('span')
   status.className='copyStatus'
   status.setAttribute('role','status')
   ;(button.closest('[role=dialog],.profileScreen')||root).append(status)
   let timer
   function reset(){
     clearTimeout(timer)
     mark.classList.remove('copied')
     status.remove()
     if(clear===reset)clear=null
   }
   clear=reset
   const current=()=>clear===reset&&root.contains(button)&&!button.closest('[inert],[hidden]')
   let error
   try{
     await copyOut(value)
   }catch{error='Не удалось скопировать'}
   if(clear!==reset)return
   if(!current())return reset()
   if(error){reset();notify(error);return}
   mark.classList.add('copied')
   status.textContent='Скопировано'
   timer=setTimeout(()=>{
     const visible=current()
     reset()
     if(visible)done?.()
   },1200)
 }
}

// Keep the button mounted through tab changes, polling and username edits.
function updateAccountButton(button,user,ava){
 button.hidden=!user
 if(!user){button._avatar=null;button.replaceChildren();button.removeAttribute('aria-label');return}
 const handle=String(user.username||'').replace(/^@/,'')
 const note=handle?'@'+handle:'Выбрать имя пользователя'
 const label='Мой профиль · '+user.name+' · '+note
 const content=ava(user,45)
 if(button.getAttribute('aria-label')!==label)button.setAttribute('aria-label',label)
 if(button._avatar!==content){button.innerHTML=content;button._avatar=content}
}

function accountDialog({dialog,db,me,get,esc,icon,ava,root,act,announce,copyText}){
 const user=get(me)
 const handle=String(user.username||'').replace(/^@/,''),code=String(user.staffCode??'')
 const heading=ava(user,46)+'<span class="col"><strong class="ell">'+esc(user.name)+'</strong>'+
   (code?'<small class="ell">Код сотрудника · '+esc(code)+'</small>':'')+'</span>'
 const identity=code?'<button type="button" class="accountIdentity cursor-interaction" data-account="copy" aria-label="Скопировать код сотрудника · '+esc(code)+'">'+heading+icon('Copy',18)+'</button>':
   '<div class="accountIdentity">'+heading+'</div>'
 const formHtml='<form class="accountForm" novalidate>'+identity+
  '<label class="accountLabel"><span>Имя пользователя</span><span class="accountField"><i aria-hidden="true">@</i>'+
  '<input class="accountInput" aria-label="Имя пользователя" value="'+esc(handle)+'" placeholder="Имя в AMBAR" maxlength="80" autocomplete="off" autocorrect="off" autocapitalize="none" spellcheck="false" enterkeyhint="done"></span></label>'+
  '<small class="accountHelp"></small>'+
  '<small class="accountError" role="alert" hidden></small>'+
  '<button class="accountSave cursor-interaction" type="submit" data-account="save" disabled>Сохранить</button></form>'
 dialog('myAccount','Мой профиль',formHtml,true)
 const form=root.querySelector('.accountForm'),input=form.querySelector('input'),save=form.querySelector('.accountSave')
 const error=form.querySelector('.accountError'),help=form.querySelector('.accountHelp'),copy=form.querySelector('[data-account="copy"]')
 let saving=false
 if(copy)copy.onclick=()=>copyText(copy,code)
 const problem=text=>{
   error.textContent=text;error.hidden=!text;help.hidden=!!text
   input.setAttribute('aria-invalid',String(!!text))
   save.disabled=!!text||saving||input.value===handle
 }
 function validate(){
   const value=input.value.normalize('NFC').replace(/^@/,'')
   if(input.value!==value)input.value=value
   if(!/^[A-Za-zА-Яа-яЁё0-9_]{3,32}$/.test(value)){
     problem(!value?'Введите имя пользователя':value.length<3||value.length>32?'Нужно от 3 до 32 символов':'Допустимы русские и латинские буквы, цифры и знак _')
     return
   }
   if(db.users.some(u=>u.id!==me&&String(u.username||'').toLowerCase()===value.toLowerCase())){
     problem('Это имя уже занято');return
   }
   problem('')
   return value
 }
 input.oninput=e=>{if(!e.isComposing)validate()}
 input.oncompositionend=validate
 form.onsubmit=async e=>{
   e.preventDefault()
   if(saving||!form.isConnected)return
   const value=validate()
   if(!value||value===handle)return
   saving=true;save.disabled=true;input.readOnly=true
   save.textContent='Сохранение…'
   try{
     const result=await act('username',{value})
     if(form.isConnected&&!result)problem('Повторите попытку')
     else if(get(me)?.username===value)announce('Имя сохранено')
   }catch(err){
     if(!form.isConnected)return
     problem(err.status===409?'Это имя уже занято':'Не удалось сохранить имя. Попробуйте ещё раз')
   }finally{
     saving=false
     if(form.isConnected){input.readOnly=false;save.textContent='Сохранить';save.disabled=false}
   }
 }
}

// A single invitation opens the limited preview directly. Only the server
// supplied title and sender are used on this side of the access boundary.
function invitationRow({invites,btn,icon,esc,face,get}){
  if(!invites.length)return ''
  const count=invites.length,first=invites[0],many=count>1
  const title=many?'Приглашения':first.name
  const by=many?invites.slice(0,3).map(i=>i.name).join(', '):'Приглашает '+get(first.from).name
  const label=many?'Приглашения · '+count:'Приглашение в группу «'+title+'». '+by
  const avatar=many?icon('InviteMail',22):face({type:'group',name:first.name},42)
  const badge=many?'':'<span class="invMail">'+icon('InviteMail',12)+'</span>'
  return btn('invites',label,'<span class="invFaces" aria-hidden="true">'+avatar+badge+'</span>'+
    '<span class="invSummary"><strong class="ell"><bdi>'+esc(title)+'</bdi></strong><small class="ell"><bdi>'+esc(by)+'</bdi></small></span>'+
    (many?'<b>'+count+'</b>':'')+icon('ChevronRight',16),'invRow invBundle')
}

function invitationList({invites,btn,esc,face,get,empty,icon}){
  const cards=invites.map(inv=>{
    const avatar=face({type:'group',name:inv.name},45)
    const group='<h3><bdi>'+esc(inv.name)+'</bdi></h3>'
    const by='<p>Приглашает <bdi>'+esc(get(inv.from).name)+'</bdi></p>'
    const body='<div class="invHeading">'+avatar+'<div>'+group+by+'</div>'+icon('ChevronRight',17)+'</div>'
    return btn('previewInvite:'+inv.id,'Посмотреть '+inv.name,body,'invite invCard','data-inv-id="'+esc(inv.id)+'"')
  }).join('')
  return '<div class="scroll invDeck">'+(cards||empty('Новых приглашений нет','MailCheck'))+'</div>'
}

// No links, downloads, data-mid attributes, actions or normal feed handlers.
// Consecutive messages share one name and the last message carries the avatar.
function invitationMessages({messages,get,ava,icon,day,now,esc,type,duration,empty}){
  const same=(a,b)=>a&&b&&a.author===b.author&&day(a.ts)===day(b.ts)&&Math.abs(b.ts-a.ts)<300000
  return messages.map((m,i)=>{
    const user=get(m.author),d=day(m.ts),prev=messages[i-1]
    const date=!prev||day(prev.ts)!==d?'<div class="previewDate">'+esc(d)+'</div>':''
    const first=!same(prev,m),tail=!same(m,messages[i+1]),f=m.file
    const author=first?'<b><bdi>'+esc(user.name)+'</bdi></b>':''
    const file=f?'<div class="invFile">'+icon(f.voice?'Mic':type(f)==='image'?'Image':type(f)==='video'?'HubVideo':'FileText',18)+
      esc(f.round?'Видеосообщение · '+duration(Math.ceil(f.duration)):f.voice?'Голосовое · '+duration(Math.round(f.duration||0)):f.name||'Вложение')+'</div>':''
    return date+'<div class="invMsg'+(first?' start':'')+(tail?' tail':'')+'">'+
      (tail?ava(user,32):'')+'<div class="bub">'+author+file+'<span class="words" dir="auto">'+messageText(m.text,esc,false)+'</span><time>'+now(m.ts)+'</time></div></div>'
  }).join('')||empty('В группе пока нет сообщений','MessageCircle')
}

// Keep the original spelling in the bubble and use only parsed HTTP(S) destinations.
function* messageURLs(text){
 for(const hit of text.matchAll(/https?:\/\/[^\s<>"'«»“”‘’]+/gi)){
   if(hit.index&&/[\p{L}\p{N}_]/u.test(text[hit.index-1]))continue
   const raw=hit[0],authority=raw.match(/^https?:\/\/([^/?#]+)/i)?.[1]
   if(!authority||authority.includes('@')||/[\\\u0000-\u001f\u007f]/.test(raw))continue
   // Drop surrounding punctuation, but keep balanced brackets in paths and IPv6 hosts.
   const surplus={')':raw.split(')').length-raw.split('(').length,']':raw.split(']').length-raw.split('[').length,'}':raw.split('}').length-raw.split('{').length}
   let end=raw.length
   while(end){
     const c=raw[end-1]
     if(surplus[c]>0)surplus[c]--
     else if(!/[.,!?:;…]/.test(c))break
     end--
   }
   const label=raw.slice(0,end)
   let url
   try{url=new URL(label)}catch{continue}
   if(['http:','https:'].includes(url.protocol)&&!url.username&&!url.password)yield {start:hit.index,label,url}
 }
}
function messageLinks(m){
 const urls=new Map()
 for(const text of [m.text,m.caption,m.file?.caption]){
   if(text)for(const {url} of messageURLs(String(text)))urls.set(url.href,url)
 }
 return [...urls.values()]
}
function messageText(text,esc,allowExternal=true){
 text=String(text??'')
 let html='',cursor=0
 for(const {start,label,url} of messageURLs(text)){
   html+=esc(text.slice(cursor,start))
   html+=allowExternal?
     '<a class="messageLink cursor-interaction" href="'+esc(url.href)+'" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">'+esc(label)+'</a>':
     '<span class="messageLink">'+esc(label)+'</span>'
   cursor=start+label.length
 }
 return html+esc(text.slice(cursor))
}
function wireShared({el,service,icon,esc,day,now,bytes,duration,type,jump,fail,haptic,playback,roomId,allowExternal=false}){
 const tabs={media:'Медиа',files:'Файлы',music:'Музыка',voice:'Голосовые',links:'Ссылки'}
 const empty={media:'Пока нет фото и видео',files:'Пока нет файлов',music:'Пока нет музыки',voice:'Пока нет голосовых',links:'Пока нет ссылок'}
 const keyOf={image:'media',video:'media',file:'files',audio:'music',voice:'voice'}
 const $=(sel,node=el)=>node.querySelector(sel)
 const action=(what,label,html,cls,attrs='')=>'<button type="button" class="cursor-interaction '+cls+'" aria-label="'+esc(label)+'" data-shared="'+what+'" '+attrs+'>'+html+'</button>'
 const describe=m=>day(m.ts)+' · '+now(m.ts)
 const stamp=t=>duration(Math.max(0,Math.floor(t||0)))
 const original=id=>action('jump:'+id,'К сообщению',icon('ChevronRight',18),'shJump')
 const events=new AbortController(),listen=(target,name,fn)=>target.addEventListener(name,fn,{signal:events.signal})
 const opened=new Set(),downloads=new Map()
 let selected='media',manual=false,groups={},byId=new Map(),painted='',playingRow=null,viewer=null,dead=false
 const keys=Object.keys(tabs)
 el.innerHTML='<div class="shTabs" role="tablist" aria-label="Общие материалы">'+
   '<i class="tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
   keys.map(k=>action('tab:'+k,tabs[k],tabs[k],'shTab','role="tab"')).join('')+
   '</div></div><div class="shBody" role="tabpanel"></div>'
 const rail=$('.shTabs'),body=$('.shBody'),options=[...rail.querySelectorAll('button')]
 const lens=wireTabLens({nav:rail,signal:events.signal,haptic:()=>haptic?.(),initial:0,scrollable:true,variable:true})
 function align(){
   const w=rail.clientWidth
   if(!w)return
   const label=w<353?'Голос':'Голосовые'
   if(options[3].textContent!==label)options[3].textContent=label
   rail.style.fontSize=Math.min(15,Math.max(10,w/(w<353?24:26)))+'px'
   lens.select(keys.indexOf(selected),false)
 }
 const resize=new ResizeObserver(align)
 resize.observe(rail)
 align()
 function tile({id,file:f}){
   const video=type(f)==='video'
   return action('view:'+id,video?'Смотреть видео':'Открыть фото',icon(video?'CirclePlay':'Image',23)+
     (video?'<span>'+icon('Play',12)+'<small></small></span>':''),'shTile','data-thumb="'+id+'"')
 }
 function linkRow({m,url}){
   const label=esc(url.hostname)
   const text='<span class="shLetter">'+esc(url.hostname[0].toUpperCase())+'</span><span class="shInfo"><b>'+label+'</b><small>'+esc(url.href)+'</small></span>'
   const primary=allowExternal?'<a class="shPrimary cursor-interaction" data-shared="link:'+m.id+'" href="'+esc(url.href)+'" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">'+text+'</a>':
     action('link:'+m.id,'К сообщению со ссылкой · '+url.hostname,text,'shPrimary')
   return '<div class="shRow">'+primary+original(m.id)+'</div>'
 }
 function fileRow(m){
   const f=m.file
   const html='<span class="shLetter">'+icon('FileText',21)+'</span><span class="shInfo"><b>'+esc(f.name)+'</b><small>'+
     esc((f.size?bytes(f.size)+' · ':'')+describe(m))+'</small></span>'+icon('Download',18)
   return '<div class="shRow">'+action('save:'+m.id,'Скачать '+f.name,html,'shPrimary')+original(m.id)+'</div>'
 }
 function soundRow(m){
   const f=m.file,id=m.id,voice=type(f)==='voice',title=voice?describe(m):f.name
   const text=voice&&f.transcript,expanded=opened.has(id)
   return '<div class="shClip" data-aid="'+id+'"><div class="shRow">'+
     action('play:'+id,'Воспроизвести · '+title,icon('Play',18),'shListen','aria-pressed="false"')+
     '<div class="shTrack"><b>'+esc(title)+'</b><div><input type="range" min="0" max="1000" value="0" data-shared="seek:'+id+'" aria-label="Перемотка"><small>'+
       (f.duration?stamp(Math.round(f.duration)):'0:00')+'</small></div></div>'+
     (text?action('transcript:'+id,'Расшифровка','А'+icon('ChevronDown',13),'shLetters','aria-expanded="'+expanded+'"'):'')+original(id)+'</div>'+
     (text?'<div class="shTranscript" '+(expanded?'':'hidden')+'>'+esc(text)+'</div>':
       voice&&f.asr==='queued'?'<small class="shCaption">Распознаём речь…</small>':'')+'</div>'
 }

 // One temporary URL per consumer. A stale completion is released, never attached to a reused row.
 function release(src){if(src?.startsWith('blob:'))URL.revokeObjectURL(src)}
 async function source(file,current,download=false){
   const blob=await service.blob(file)
   if(dead||!current())return
   if(typeof blob==='string'){
     if(!/^data:(image|video|audio)\//i.test(blob)&&!(download&&/^data:(application\/(pdf|zip|octet-stream)|text\/plain)[;,]/i.test(blob)))throw Error('Файл недоступен')
     return blob
   }
   return URL.createObjectURL(blob)
 }
 function detach(node){
   if(!node)return
   const src=node.getAttribute('src')
   node.pause?.()
   node.removeAttribute('src')
   node.load?.()
   node.remove()
   release(src)
 }
 const waiting=new Set(),wanted=new Map()
 let jobs=0
 function flush(){
   while(!dead&&jobs<3&&waiting.size){
     const cell=waiting.values().next().value
     waiting.delete(cell)
     const ticket=wanted.get(cell),file=byId.get(+cell.dataset.thumb)?.file
     if(!ticket||!file)continue
     const valid=()=>!dead&&wanted.get(cell)===ticket
     jobs++
     source(file,valid).then(src=>{
       if(!src||!valid())return release(src)
       const video=type(file)==='video',node=document.createElement(video?'video':'img')
       if(video){
         node.muted=true;node.playsInline=true;node.preload='metadata'
         node.onloadedmetadata=()=>{if(valid()&&Number.isFinite(node.duration))$('small',cell).textContent=stamp(node.duration)}
       }else{node.alt='';node.decoding='async'}
       node.onerror=()=>{if(valid()){detach(node);cell.classList.add('shMissing')}}
       node.src=src;cell.prepend(node)
     }).catch(()=>{if(valid())cell.classList.add('shMissing')}).finally(()=>{jobs--;flush()})
   }
 }
 const observer=new IntersectionObserver(entries=>{
   for(const {target:cell,isIntersecting} of entries){
     if(!body.contains(cell))continue
     if(isIntersecting&&!wanted.has(cell)){wanted.set(cell,{});waiting.add(cell)}
     else if(!isIntersecting){wanted.delete(cell);waiting.delete(cell);detach($('img,video',cell))}
   }
   flush()
 },{root:el.closest('.profileScroll'),rootMargin:'90px 0px'})
 function clearTiles(){
   observer.disconnect();waiting.clear();wanted.clear()
   body.querySelectorAll('img,video').forEach(detach)
 }

 // The library mirrors the messenger player. Its rows can go away while a track plays.
 function paintSound(row,track){
   const ctrl=$('.shListen',row),seek=$('input',row),a=track?.media
   const active=!!a&&!a.paused&&!a.ended
   const total=Number.isFinite(a?.duration)&&a.duration>0?a.duration:byId.get(+row.dataset.aid)?.file?.duration||0
   const time=a?.currentTime||0,progress=total?Math.min(time/total,1):0
   if(ctrl.getAttribute('aria-pressed')!==String(active)){
     ctrl.setAttribute('aria-pressed',String(active));ctrl.setAttribute('aria-label',active?'Пауза':'Воспроизвести')
     ctrl.innerHTML=icon(active?'Pause':'Play',18)
   }
   ctrl.toggleAttribute('data-busy',!!track&&!a)
   seek.value=Math.round(progress*1000)
   seek.style.setProperty('--played',progress*100+'%')
   seek.setAttribute('aria-valuetext',stamp(time)+' из '+stamp(total))
   $('small',row).textContent=time||active?stamp(time):stamp(Math.round(total))
 }
 function syncAudio(){
   if(dead)return
   const track=playback.current()
   const row=track&&track.room===roomId()&&byId.get(track.id)?.file?.id===track.file.id?
     $('[data-aid="'+track.id+'"]',body):null
   if(playingRow&&playingRow!==row&&body.contains(playingRow))paintSound(playingRow,null)
   playingRow=row
   if(row)paintSound(row,track)
 }
 const unsubscribe=playback.listen(syncAudio)
 function pause(){
   viewer?.node.querySelector('video')?.pause()
 }
 async function sound(m,fraction){
   const rid=roomId()
   if(!dead&&rid)await playback.audio(rid,m,fraction)
 }

 function closePreview(){
   if(!viewer)return false
   const {node,trigger}=viewer
   viewer=null
   const media=$('img,video',node)
   if(media){
     media.onplay=media.onerror=null
     // A playing video takes its URL with it. Other previews are owned here.
     if(playback.current()?.media===media)playback.detach(media)
     else detach(media)
   }
   node.remove()
   rail.inert=body.inert=false
   if(!dead&&trigger.isConnected)trigger.focus({preventScroll:true})
   return true
 }
 async function view(m,trigger){
   closePreview()
   const rid=roomId(),video=type(m.file)==='video'
   const node=document.createElement('div')
   const current=viewer={node,id:m.id,file:m.file.id,trigger}
   node.className='shViewer';node.setAttribute('role','dialog');node.setAttribute('aria-modal','true')
   node.setAttribute('aria-label',video?'Просмотр видео':'Просмотр фото')
   node.innerHTML='<div class="shTools">'+action('close','Закрыть',icon('X',22),'shClose')+
     '<small>'+esc(describe(m))+'</small>'+action('save:'+m.id,'Скачать',icon('Download',21),'shSave')+'</div>'+
     '<div class="shStage"><span role="status">Загрузка…</span></div>'+
     action('jump:'+m.id,'К сообщению','К сообщению'+icon('ChevronRight',16),'shOrigin')
   rail.inert=body.inert=true
   el.append(node);$('.shClose',node).focus({preventScroll:true})
   try{
     const src=await source(m.file,()=>viewer===current)
     if(!src||viewer!==current)return release(src)
     const media=document.createElement(video?'video':'img')
     if(video){
       media.controls=true;media.playsInline=true;media.preload='metadata'
       media.onplay=()=>{
         if(dead||viewer!==current||!rid||rid!==roomId()||byId.get(m.id)?.file?.id!==m.file.id)return media.pause()
         playback.video(rid,m,media)
       }
     }else media.alt=m.file.name
     media.onerror=()=>{if(viewer===current){detach(media);$('.shStage',node).textContent='Не удалось открыть файл'}}
     media.src=src
     $('.shStage',node).replaceChildren(media)
   }catch(e){if(viewer===current){closePreview();fail(e)}}
 }
 async function save(m){
   const src=await source(m.file,()=>byId.get(m.id)?.file?.id===m.file.id,true)
   if(!src||dead)return release(src)
   try{await saveOut(src,m.file)}catch(e){release(src);throw e}
   if(src.startsWith('blob:'))downloads.set(src,setTimeout(()=>{downloads.delete(src);release(src)},30000))
 }

 function render(){
   const list=groups[selected]||[]
   for(const b of options){
     const on=b.dataset.shared==='tab:'+selected
     b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1
   }
   const draw={media:tile,files:fileRow,voice:soundRow,music:soundRow,links:linkRow}[selected]
   const html=list.length?list.map(draw).join(''):'<div class="shEmpty">'+empty[selected]+'</div>'
   const signature=selected+html+(selected==='media'?list.map(m=>m.file.id).join(','):'')
   if(painted===signature)return
   painted=signature
   clearTiles()
   body.classList.toggle('shGrid',selected==='media'&&!!list.length)
   body.setAttribute('aria-label',tabs[selected])
   body.innerHTML=html
   body.querySelectorAll('[data-thumb]').forEach(cell=>observer.observe(cell))
   syncAudio()
 }
 function update(messages){
   if(dead)return
   groups={media:[],files:[],music:[],voice:[],links:[]}
   byId=new Map()
   for(let i=messages.length-1;i>=0;i--){
     const m=messages[i]
     if(!m||m.deleted||!Number.isSafeInteger(m.id)||byId.has(m.id))continue
     byId.set(m.id,m)
     if(m.file)groups[keyOf[type(m.file)]||'files'].push(m)
     for(const url of messageLinks(m))groups.links.push({m,url})
   }
   for(const k of opened)if(!byId.has(k))opened.delete(k)
   if(viewer&&byId.get(viewer.id)?.file?.id!==viewer.file)closePreview()
   if(!manual&&!playingRow&&!viewer){
     const first=keys.find(k=>groups[k].length)||'media'
     if(first!==selected){selected=first;lens.select(keys.indexOf(first),false)}
   }
   render()
 }
 function select(k){
   manual=true
   if(selected===k)return
   const lifted=rail.classList.contains('isLifting')
   selected=k;lens.select(keys.indexOf(k),true);render()
   if(!lifted)haptic?.()
 }
 async function activate(control){
   const [act,key]=control.dataset.shared.split(':'),m=byId.get(+key)
   if(act==='tab')return select(key)
   if(act==='close')return closePreview()
   if(!m)return
   if(act==='jump'||act==='link'){closePreview();return jump(m.id)}
   if(act==='save')return save(m)
   if(act==='view')return view(m,control)
   if(act==='play')return sound(m)
   if(act==='transcript'){
     const expanded=!opened.has(m.id)
     if(expanded)opened.add(m.id);else opened.delete(m.id)
     control.setAttribute('aria-expanded',String(expanded))
     $('.shTranscript',control.closest('.shClip')).hidden=!expanded
     haptic?.()
   }
 }
 listen(el,'click',e=>{
   const ctrl=e.target.closest('[data-shared]')
   if(!ctrl)return
   e.stopPropagation()
   if(ctrl.tagName==='A'&&allowExternal){e.preventDefault();pause();openOut(ctrl.href);return}
   activate(ctrl).catch(fail)
 })
 listen(el,'input',e=>{
   const key=e.target.dataset.shared
   if(!key?.startsWith('seek:'))return
   const m=byId.get(+key.slice(5))
   if(m)sound(m,e.target.valueAsNumber/1000).catch(fail)
 })
 listen(el,'wheel',e=>{if(viewer&&!e.ctrlKey)e.preventDefault()})
 listen(el,'keydown',e=>{
   if(viewer&&e.key==='Escape'){e.preventDefault();e.stopPropagation();closePreview();return}
   if(viewer&&e.key==='Tab'){
     const first=$('.shClose',viewer.node),last=$('.shOrigin',viewer.node)
     if(e.target===(e.shiftKey?first:last)){e.preventDefault();(e.shiftKey?last:first).focus({preventScroll:true})}
     return
   }
   if(!options.includes(e.target))return
   const i=options.indexOf(e.target),n=keys.length
   const to={ArrowLeft:(i+n-1)%n,ArrowRight:(i+1)%n,Home:0,End:n-1}[e.key]
   if(to===undefined)return
   e.preventDefault();select(keys[to]);options[to].focus()
 })
 function destroy(){
   dead=true;unsubscribe();events.abort();resize.disconnect();clearTiles();closePreview()
   downloads.forEach((timer,src)=>{clearTimeout(timer);release(src)})
   downloads.clear();byId.clear();opened.clear();groups={};painted=''
   el.replaceChildren()
 }
 return {update,destroy,pause,closePreview}
}

// Preview paints the current room in place, keeping the composer and scroll position intact. Only Apply writes to the service.
function wireChatThemes({root,service,signal,icon,esc,ava,role,lastSeen,actor,room,act,haptic,reduced,motion,stopTrack,allowLocal,showRoom,onDone}){
 const styles={default:['Сияние',SKY.glow],love:['Любовь',SKY.heart],forest:['Лес',SKY.tree],midnight:['Снег',SKY.snow],dusk:['Кристалл',SKY.gem],lagoon:['Лагуна',SKY.waves],graphite:['Графит',SKY.orbit]}
 let pane,store,scene,token=0,edit,scope='',photoURL='',serial=0
 const cache=new Map()
 function persist(key,file){
   if(service.demo||!allowLocal){
     if(file===null)cache.delete(key)
     else if(file)cache.set(key,file)
     return Promise.resolve(cache.get(key))
   }
   if(!store)store=new Promise((resolve,reject)=>{
     const req=indexedDB.open('ambar-chat-backgrounds',1)
     req.onupgradeneeded=()=>req.result.createObjectStore('photos')
     req.onsuccess=()=>{req.result.onversionchange=()=>req.result.close();resolve(req.result)}
     req.onerror=()=>reject(req.error)
   })
   return store.then(db=>new Promise((resolve,reject)=>{
     const tx=db.transaction('photos',file===undefined?'readonly':'readwrite'),photos=tx.objectStore('photos')
     const req=file===null?photos.delete(key):file?photos.put(file,key):photos.get(key)
     tx.oncomplete=()=>resolve(req.result)
     tx.onabort=()=>reject(tx.error)
   }))
 }
 const keyOf=(actor,id)=>JSON.stringify([actor,id])
 function refresh(){
   const el=root.querySelector('main.room')
   const r=room(),id=actor(),choice=r?.wallpaper||'default'
   if(!el)return
   if(edit){
      if(edit.me===id&&edit.source===r?.id)return
      close();return
   }
   el.dataset.wallpaper=choice
   const key=keyOf(id,r?.id),use=choice.startsWith('photo')?key:''
   if(scope===use&&scene===el)return
   serial++;scene=el;scope=use
   if(photoURL)URL.revokeObjectURL(photoURL)
   photoURL='';el.style.removeProperty('--privatePhoto')
   const n=serial
   if(use)persist(key).then(file=>{
     if(!file||serial!==n||signal.aborted)return
     photoURL=URL.createObjectURL(file)
     el.style.setProperty('--privatePhoto','url('+photoURL+')')
   }).catch(()=>{})
 }
 function close(){
   if(!edit)return false
   const d=edit
   edit=null;token++
   d.observer?.disconnect()
   d.target.classList.remove('themeEditing','themeVacant')
   d.target.style.removeProperty('--previewPhoto')
   d.target.style.removeProperty('--themeLift')
   for(const node of d.locked)node.inert=false
   d.placeholder?.remove();d.newPaper?.remove()
   pane?.remove();pane=null
   if(d.url)URL.revokeObjectURL(d.url)
   if(!signal.aborted)refresh()
   return true
 }
 function valid(){
   if(edit&&(actor()!==edit.me||edit.source!==room()?.id||edit.rid&&!edit.exists(edit.rid)||
      !edit.empty&&room()?.type==='group'&&room().owner!==edit.me))close()
 }
 function dismiss(saved=false){
   const d=edit
   if(!d)return false
   if(d.closing||d.saving&&!saved)return true
   d.closing=true
   const tray=pane?.querySelector('.themeTray')
   const finish=()=>{
     if(d!==edit)return
     close()
     if(saved&&d.empty)showRoom(d.rid)
     else if(!d.empty)d.target.querySelector('.identity')?.focus({preventScroll:true})
     onDone()
   }
   if(!saved)d.target.dataset.wallpaper=d.empty?'default':room()?.wallpaper||'default'
   if(!tray){finish();return true}
   d.observer?.disconnect()
   d.target.classList.remove('themeEditing')
   const anim=motion(tray,[{transform:getComputedStyle(tray).transform},{transform:'translateY(calc(100% + 45px))'}],245,{easing:'cubic-bezier(.36,.08,.23,1)',fill:'forwards'})
   if(anim)anim.finished.then(finish,finish);else finish()
   return true
 }
 async function open({r,user,exists,leaveProfile}){
   if(r?.type==='group'&&r.owner!==actor())return
   close();stopTrack()
   const me=actor(),start=r?.wallpaper||'default'
   const gen=++token
   const target=root.querySelector('main.room')
   const d=edit={me,rid:r?.id,source:room()?.id,empty:!r,exists,target,url:'',file:null,locked:[]}
   if(!r){
     // No conversation is created by looking at a contact's theme.
     target.classList.add('themeVacant')
     target.dataset.wallpaper='default'
     if(!target.querySelector('.paper')){
       d.newPaper=document.createElement('div');d.newPaper.className='paper';target.append(d.newPaper)
     }
     d.placeholder=document.createElement('div');d.placeholder.className='themeBlank'
     d.placeholder.innerHTML=ava(user,40)+'<div class="col"><strong class="ell">'+esc(user.name)+'</strong><small class="ell">'+esc(lastSeen(user)||role(user))+'</small></div>'
     target.append(d.placeholder)
   }
   if(leaveProfile)await leaveProfile()
   if(edit!==d||gen!==token||signal.aborted)return
   valid();if(edit!==d)return
   const el=pane=document.createElement('section')
   let key=start.replace(/-day$/,''),light=start.endsWith('-day'),busy=false,selection=0
   if(!styles[key]&&key!=='photo')key='default'
   el.className='themeStage';el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-label','Тема чата')
   for(const node of [...target.children,...root.querySelectorAll('.inbox,.hubDock,.hubPane')]){
     if(!node.inert){node.inert=true;d.locked.push(node)}
   }
   const button=(k,label,html,cl='')=>'<button type="button" class="cursor-interaction '+cl+'" aria-label="'+label+'" data-theme="'+k+'">'+html+'</button>'
   const options=Object.entries(styles).map(([v,[label,glyph]])=>
     '<button type="button" aria-label="'+label+'" class="cursor-interaction themeCard" data-profile="wallpaper" data-value="'+v+'" data-wallpaper="'+v+'"><span class="paper"></span><i></i><i></i><span class="symbol">'+glyph+'</span></button>').join('')
   const photo=button('photo','Выбрать фото',icon('Images',25)+'<small>Фото</small>','themeCard photoChoice')
   el.innerHTML='<div class="themeTray"><div class="themeTopbar">'+button('cancel','Отмена',icon('X',24),'glass')+'<div><h2>Тема чата</h2><small class="themeScope" aria-live="polite"></small></div>'+button('day','Светлая тема',icon('MoonStar',24),'glass')+'</div>'+
     '<div class="themeRail">'+photo+options+'</div><input hidden type="file" class="themeFile" accept="image/png,image/webp,image/jpeg,image/avif"><div class="themeStatus" role="status" hidden></div>'+button('apply','Применить тему','Применить тему','themeApply')+'</div>'
   target.append(el)
   const q=s=>el.querySelector(s),field=q('.themeFile'),day=q('[data-theme=day]'),rail=q('.themeRail'),apply=q('.themeApply')
   const note=t=>{q('.themeStatus').textContent=t;q('.themeStatus').hidden=!t}
   const value=()=>key+(light?'-day':'')
   function update(animate=true){
     target.dataset.wallpaper=el.dataset.wallpaper=value()
     q('.themeScope').textContent=key==='photo'?'Фото · Только для вас':styles[key][0]+(r?.type==='group'?' · Для всей группы':' · Для обоих')
     day.setAttribute('aria-pressed',String(light));day.setAttribute('aria-label',light?'Тёмная тема':'Светлая тема')
     day.innerHTML=icon(light?'Sun':'MoonStar',23)
     for(const b of rail.children){
       b.dataset.wallpaper=(b.dataset.value||'photo')+(light?'-day':'')
       b.setAttribute('aria-pressed',String(b.dataset.wallpaper===value()))
     }
     const chosen=q('.themeCard[aria-pressed=true]')
     const left=Math.max(0,chosen.offsetLeft+chosen.clientWidth/2-rail.clientWidth/2)
     rail.scrollTo({left,behavior:animate&&!reduced()?'smooth':'instant'})
     if(animate){
       const paper=target.querySelector(':scope > .paper')
       motion(paper,[{opacity:.04},{opacity:getComputedStyle(paper).opacity}],225)
     }
     const changed=value()!==start||!!d.file&&key==='photo'
     apply.dataset.dirty=String(changed)
     apply.textContent=changed?'Применить тему':'Выбрать фото из галереи'
     apply.setAttribute('aria-label',apply.textContent)
   }
   update(false)
   const tray=q('.themeTray'),feed=target.querySelector('.feed')
   function position(){
     if(edit!==d||d.closing||!feed||d.empty)return
     const nearEnd=feed.scrollHeight-feed.scrollTop-feed.clientHeight<48
     const lift=nearEnd?Math.max(0,feed.offsetTop+feed.clientHeight-tray.offsetTop):0
     target.style.setProperty('--themeLift',lift+'px')
   }
   position()
   d.observer=new ResizeObserver(position)
   d.observer.observe(tray);d.observer.observe(target)
   target.classList.add('themeEditing')
   q('[data-theme=cancel]').focus({preventScroll:true})
   motion(tray,[{transform:'translateY(calc(100% + 45px))'},{transform:'none'}],340,{easing:'cubic-bezier(.18,.84,.21,1)'})
   function photoURLFor(file){
     if(d.url)URL.revokeObjectURL(d.url)
     d.url=URL.createObjectURL(file)
     target.style.setProperty('--previewPhoto','url('+d.url+')')
   }
   field.onchange=async()=>{
     const file=field.files[0];field.value=''
     if(!file||busy||d.closing)return
     if(!/^image\/(png|webp|jpeg|avif)$/.test(file.type)||file.size>12*1024*1024)return note('Выберите фото JPG, PNG, WebP или AVIF до 12 МБ')
     const n=++selection,tmp=URL.createObjectURL(file)
     try{
       const img=new Image();img.src=tmp;await img.decode()
       if(gen!==token||n!==selection||busy||d.closing)return
       if(img.naturalWidth*img.naturalHeight>32000000)return note('Выберите фото до 32 Мп')
       note('');key='photo';d.file=file;photoURLFor(file);update()
     }catch{if(gen===token)note('Не удалось открыть фото')}
     finally{URL.revokeObjectURL(tmp)}
   }
   const save=async()=>{
     if(busy||gen!==token)return
     if(apply.dataset.dirty==='false'){field.click();return}
     busy=d.saving=true;apply.disabled=true;note('')
     try{
       if(!d.rid){
         const res=await act('direct',{user:user.id})
         if(token!==gen||actor()!==me)return
         d.rid=res?.room
       }
       if(!d.rid)throw Error('Диалог недоступен')
       const dest=keyOf(me,d.rid)
       const replacing=key==='photo'&&!!d.file
       const previous=replacing?await persist(dest):null
       if(gen!==token||me!==actor())return
       if(replacing)await persist(dest,d.file)
       try{
         if(gen!==token||me!==actor())return
         const res=await act('wallpaper',{room:d.rid,value:value()})
         if(!res||res.ok===false)throw Error('Повторите попытку')
         d.applied=true
       }finally{
         if(replacing&&!d.applied)await persist(dest,previous||null)
       }
       if(gen!==token||me!==actor())return
       if(key!=='photo'&&start.startsWith('photo'))persist(dest,null).catch(()=>{})
       if(d.file&&key==='photo'&&!d.empty){
         serial++;if(photoURL)URL.revokeObjectURL(photoURL)
         photoURL=d.url;d.url='';scope=dest;scene=target
         target.style.setProperty('--privatePhoto','url('+photoURL+')')
       }
       dismiss(true)
     }catch{if(token===gen)note('Не удалось сохранить тему. Попробуйте ещё раз.')}
     finally{d.saving=busy=false;apply.disabled=false}
   }
   el.onclick=e=>{
     e.stopPropagation()
     if(d.closing)return
     if(e.target===el){dismiss();return}
     const b=e.target.closest('button')
     if(!b||busy)return
     note('')
     switch(b.dataset.theme){
       case 'cancel':dismiss();return
       case 'day':light=!light;break
       case 'apply':save();return
       case 'photo':field.click();return
       default:if(!styles[b.dataset.value])return;selection++;key=b.dataset.value
     }
     haptic();update()
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();if(!busy)dismiss()}}
   let drag
   rail.onpointerdown=e=>{if(e.pointerType==='mouse'&&e.button===0)drag={x:e.clientX,left:rail.scrollLeft}}
   rail.onpointermove=e=>{
     if(!drag||!(e.buttons&1))return
     const dx=e.clientX-drag.x
     if(Math.abs(dx)>5||drag.active){
       drag.active=true;rail.setPointerCapture(e.pointerId);rail.scrollLeft=drag.left-dx
     }
   }
   rail.onpointerup=rail.onpointercancel=()=>{drag=null}
   rail.onwheel=e=>{if(!e.deltaX&&e.deltaY&&!e.ctrlKey){rail.scrollLeft+=e.deltaY;e.preventDefault()}}
 }
 signal.addEventListener('abort',()=>{close();serial++;if(photoURL)URL.revokeObjectURL(photoURL);store?.then(db=>db.close()).catch(()=>{});cache.clear()},{once:true})
 return {open,close,dismiss,valid,refresh,active:()=>!!edit}
}

// Personal and group pictures share the same bounded, square JPEG format.
function isProfilePicture(url){
 return typeof url==='string'&&url.length<=32000&&/^data:image\/jpeg;base64,\/9j\/[a-zA-Z0-9+/]+={0,2}$/.test(url)
}
async function profilePicture(file){
 if(!/^image\/(jpeg|png|webp|avif)$/i.test(file.type))throw Error('Выберите фото в формате JPG, PNG, WebP или AVIF.')
 if(file.size>12*1024*1024)throw Error('Выберите фото размером до 12 МБ.')
 const url=URL.createObjectURL(file),img=new Image()
 try{
   img.src=url
   await img.decode()
   const w=img.naturalWidth,h=img.naturalHeight,side=Math.min(w,h)
   if(!side)throw Error()
   const c=document.createElement('canvas'),ctx=c.getContext('2d',{alpha:false})
   for(const size of [240,180,128]){
     c.width=c.height=size
     ctx.imageSmoothingQuality='high'
     ctx.drawImage(img,(w-side)/2,(h-side)/2,side,side,0,0,size,size)
     for(const quality of [.84,.7,.56]){
       const picture=c.toDataURL('image/jpeg',quality)
       if(isProfilePicture(picture))return picture
     }
   }
 }catch{
   throw Error('Не удалось открыть фото. Выберите другое изображение.')
 }finally{URL.revokeObjectURL(url)}
 throw Error('Не удалось уменьшить фото. Выберите другое изображение.')
}

// An employee has one profile, regardless of which section opened it.
// Browsing it never marks a thread read or creates an empty conversation.
function wirePerson({root,copyText,service,host,getData,icon,esc,btn,ava,role,lastSeen,summary,type,day,now,bytes,duration,motion,signal,
  playback,announce,haptic,fail,allowExternal,canCall,select,dial,saveContact,openThread,themePicker,searchThread,clearThread,onReturn}){
 let page,uid,actor,library,layer,session=0,lastBatch='',archive=[],records=[],version='',origin,actionBusy=false,token=0,before=0,hintTimer,fromChat=false
 const $=s=>page?.querySelector(s)
 const data=()=>getData()
 const person=()=>data()?.users.find(u=>u.id===uid)
 const room=()=>data()?.rooms.find(r=>r.type!=='group'&&r.members.includes(uid)&&r.members.includes(actor))
 const status=()=>[role(person()),lastSeen(person())].filter(Boolean).join(' · ')
 const active=()=>!!page
 const control=(key,label,html,cl='',attrs='')=>`<button type="button" class="cursor-interaction ${cl}" data-profile="${key}" aria-label="${esc(label)}" ${attrs}>${html}</button>`
 function hint(t){
   const el=$('.profileHint');if(!el)return
   clearTimeout(hintTimer);el.textContent=t;el.hidden=false;hintTimer=setTimeout(()=>el.hidden=true,2250)
 }
 let finishExit,editor,covered
 function release(animate=false,forTheme=false){
   finishExit?.()
   if(!page)return
   const old=page,focus=origin,lib=library
   session++;token++;editor=null;clearTimeout(hintTimer)
   library=null;page=null;uid=null;origin=null;version=lastBatch=''
   records=[];archive=[];actionBusy=false;layer='';before=0
   old.inert=true
   if(old.classList.contains('directoryProfile'))select(null)
   if(covered){covered.inert=false;covered=null}
   if(forTheme)motion(old.querySelector('.profileShade'),[{opacity:1},{opacity:0}],110,{fill:'forwards'})
   const anim=animate&&motion(old,[{transform:old.style.transform||'translateX(0)'},{transform:'translateX(102%)'}],270)
   const done=finishExit=()=>{
     if(finishExit!==done)return
     finishExit=null;lib?.destroy();old.remove()
     if(animate&&!forTheme&&!page&&!root.querySelector('.tsActive')&&focus?.isConnected&&!focus.closest('[inert]'))focus.focus({preventScroll:true})
   }
   if(!signal.aborted&&!forTheme)onReturn()
   if(anim)return anim.finished.then(done,done)
   done()
 }
 function dismiss(){
   if(!page)return
   const menu=$('.profileShade')
   menu.hidden=true;menu.replaceChildren();layer=''
   $('.profileScroll').inert=false
   $('.profileBack').inert=$('.profileEdit').inert=false
   $('[data-profile=more]')?.setAttribute('aria-expanded','false')
 }
 function back(){
   if(!page)return false
   if(editor){if(!actionBusy)closeEditor();return true}
   if(library?.closePreview?.())return true
   if(layer)dismiss()
   else release(true)
   return true
 }
 function contactMarkup(user){
   const glyph=icon('Copy',18)
   const line=(k,title,val)=>control(k,'Скопировать · '+title+' · '+val,'<span>'+title+'</span><b>'+esc(val)+'</b>'+glyph,'profileDataLine')
   const handle=String(user.username||'').trim().replace(/^@/,''),code=String(user.staffCode??'')
   return (handle?line('username','Имя пользователя','@'+handle):'')+(code?line('staffCode','Код сотрудника',code):'')+
     (user.contact?.note?'<div class="profileDataLine personNote"><span>Личная заметка</span><b>'+esc(user.contact.note)+'</b></div>':'')
 }
 function portrait(user){
   const pic=ava(user,96),el=$('.personPhoto')
   if(el._src!==pic)el.innerHTML=el._src=pic
 }
 function editing(on){
   // Keep the profile, its scroll container, and both navigation buttons in place.
   const cancel=$('.profileBack'),done=$('.profileEdit')
   page.classList.toggle('personEditor',on)
   cancel.classList.toggle('gpTextButton',on)
   cancel.setAttribute('aria-label',on?'Отмена':'Назад')
   cancel.innerHTML=on?'Отмена':icon('ChevronLeft',25)
   done.dataset.profile=on?'save':'edit'
   done.textContent=on?'Готово':'Править'
   done.setAttribute('aria-label',done.textContent)
   done.disabled=false
   if(on){
     cancel.dataset.person='back';done.dataset.person='save'
   }else{
     delete cancel.dataset.person;delete done.dataset.person
   }
 }
 function closeEditor(){
   if(!editor)return
   const {form,top}=editor
   editor=null;form.remove()
   $('.personPhotoControls').remove()
   editing(false)
   renderActions()
   $('.profileScroll').scrollTop=top
   $('.profileEdit').focus({preventScroll:true})
 }
 function editContact(){
   if(editor||layer)return
   const owner=page,user=person(),saved=user.contact||{},original=user.originalName||user.name
   const scroll=$('.profileScroll'),photoBox=$('.profilePhoto'),form=document.createElement('form')
   editor={form,top:scroll.scrollTop}
   library.pause()
   if(photoBox.getBoundingClientRect().bottom<=scroll.getBoundingClientRect().top)scroll.scrollTop=0
   editing(true)
   photoBox.insertAdjacentHTML('beforeend',`<div class="personPhotoControls">
      <button type="button" data-person="photo" class="gpCamera" aria-label="Выбрать фото контакта">${icon('Camera',32)}</button>
      <button type="button" class="gpClearPhoto ic glass" data-person="remove" aria-label="Вернуть исходное фото" hidden>${icon('Trash2',20)}</button>
    </div>`)
   form.className='personForm'
   form.autocomplete='off'
   form.setAttribute('aria-label','Править контакт')
   form.innerHTML=`
    <input type="file" accept="image/jpeg,image/png,image/webp,image/avif" data-person="file" aria-label="Фотография контакта" hidden>
    <div class="gpPhotoStatus" role="status" hidden></div>
    <div class="personFields">
      <input aria-label="Имя" data-person="first" placeholder="Имя" maxlength="64" enterkeyhint="next">
      <input aria-label="Фамилия" data-person="last" placeholder="Фамилия" maxlength="64" enterkeyhint="next">
    </div>
    <div class="personFields"><textarea aria-label="Заметка" data-person="note" placeholder="Добавить заметку" maxlength="500" rows="1"></textarea></div>
    <div class="personFields personPhotoTools">
      <button type="button" data-person="choose">${icon('Images',21)}<span></span></button>
      <button type="button" data-person="reset" hidden>${icon('UserRound',21)}<span>Вернуть исходное имя</span></button>
    </div>
   `
   $('.hubProfile').after(form)
   const field=k=>owner.querySelector('[data-person="'+k+'"]')
   const first=field('first'),last=field('last'),note=field('note'),file=field('file')
   const status=form.querySelector('.gpPhotoStatus')
   const aliases=!!(saved.first||saved.last)
   first.value=aliases?saved.first||'':original
   last.value=saved.last||'';note.value=saved.note||''
   let photo=saved.picture||'',loading=false
   const live=()=>editor?.form===form&&actor===data().me&&uid===user.id
   function draft(){
     // Unchanged directory names should keep tracking directory updates.
     const a=first.value.trim(),b=last.value.trim(),custom=!!(a||b)&&(a!==original||!!b)
     const d={first:custom?a:'',last:custom?b:'',note:note.value.trim()}
     if(photo!==(saved.picture||''))d.picture=photo
     return d
   }
   function render(message=''){
     if(!live())return
     const d=draft()
     field('save').disabled=loading||actionBusy||!Object.keys(d).some(k=>d[k]!== (saved[k]||''))
     field('choose').disabled=field('photo').disabled=field('remove').disabled=loading||actionBusy
     field('remove').hidden=!photo
     field('reset').hidden=first.value===original&&!last.value
     field('choose').querySelector('span').textContent=photo?'Заменить фото':'Установить фото'
     status.textContent=loading?'Подготовка фото…':message
     status.hidden=!status.textContent
     note.style.height='auto'
     note.style.height=Math.min(168,note.scrollHeight)+'px'
   }
   function preview(){
     portrait({...user,contact:{picture:photo}})
   }
   field('photo').onclick=field('choose').onclick=()=>file.click()
   field('remove').onclick=()=>{photo='';preview();render();field('photo').focus({preventScroll:true})}
   field('reset').onclick=()=>{first.value=original;last.value='';render();first.focus()}
   file.onchange=async()=>{
     const [item]=file.files
     file.value=''
     if(!live()||!item||loading||actionBusy)return
     loading=true;render()
     let error=''
     try{photo=await profilePicture(item);if(live())preview()}
     catch(err){error=err.message}
     finally{loading=false;render(error)}
   }
   form.oninput=()=>render()
   form.onkeydown=e=>{
     if(e.key==='Enter'&&!e.isComposing&&(e.target===first||e.target===last)){
       e.preventDefault();(e.target===first?last:note).focus()
     }
   }
   form.onsubmit=async e=>{
     e.preventDefault()
     if(!live()||actionBusy||loading||field('save').disabled)return
     actionBusy=true;form.inert=true;render()
     try{
       const result=await saveContact(uid,draft())
       if(!live())return
       if(!result||result.ok===false)throw Error('Не удалось сохранить контакт. Попробуйте ещё раз.')
       closeEditor()
     }catch(error){if(live())hint(error.message||'Не удалось сохранить контакт.')}
     finally{if(page===owner){actionBusy=false;form.inert=false;render()}}
   }
   render();field('back').focus({preventScroll:true})
 }
 function renderActions(){
   const user=person(),r=room()
   if(!page||!user||editor)return
   const choices=[]
   if(canCall(uid,'audio'))choices.push(['audio','Звонок','CallHandset'])
   if(canCall(uid,'video'))choices.push(['video','Видео','CallCamera'])
   if(!fromChat)choices.push(['message','Написать','ComposeBubble'])
   choices.push(['search','Поиск','ActionSearch'],['more','Ещё','ActionMore'])
   const html=choices.map(([key,label,glyph])=>control(key,label,'<i class="glass profileIcon">'+icon(glyph,24)+'</i><span>'+label+'</span>','profileAction',key==='message'?'data-action="dm:'+esc(uid)+'"':key==='more'?'aria-expanded="'+!!layer+'"':'')).join('')
   const target=$('.profileActions')
   if(target._html!==html){target.innerHTML=target._html=html}
   const info=$('.profileData'),content=contactMarkup(user)
   if(info._html!==content){info.innerHTML=info._html=content;info.hidden=!content}
   $('.profileName').textContent=user.name
   $('.profileSeen').textContent=status()
   portrait(user)
   if(!r)$('.profileLibraryNotice').textContent=''
 }
 function pop(kind){
   const r=room(),menu=$('.profileShade')
   library.pause()
   layer=kind
   let html=''
   if(kind==='more'){
     html=control('themes','Тема чата',icon('Images',20)+'Тема чата')+
       control('clear','Очистить историю',icon('Trash2',20)+'Очистить историю','profileDanger',r?.messages.length?'':'disabled')
   }else if(kind==='clear'){
     before=r?.messages.at(-1)?.id
     if(!before)return dismiss()
     html='<h3>Очистить историю?</h3><p>Сообщения и вложения исчезнут только у вас. У собеседника они останутся.</p><div class="profilePair">'+control('cancel','Отмена','Отмена')+control('confirmClear','Очистить','Очистить','profileDanger')+'</div>'
   }
   menu.className='profileShade '+kind
   menu.innerHTML='<div class="profileMenu glass" role="dialog" aria-modal="true" aria-label="'+({more:'Ещё',themes:'Тема чата',clear:'Очистка истории'})[kind]+'">'+html+'</div>'
   menu.hidden=false
   const box=$('.profileMenu')
   if(kind==='more'){
     const anchor=$('[data-profile=more]').getBoundingClientRect(),bounds=page.getBoundingClientRect()
     box.style.top=Math.max(9,Math.min(bounds.height-box.offsetHeight-12,anchor.bottom-bounds.top+8))+'px'
     box.style.right=Math.max(10,bounds.right-anchor.right)+'px'
   }
   $('[data-profile=more]')?.setAttribute('aria-expanded','true')
   $('.profileScroll').inert=true
   $('.profileBack').inert=$('.profileEdit').inert=true
   box.querySelector('button')?.focus({preventScroll:true})
   motion(box,[{opacity:.35,transform:'scale(.82)'},{opacity:1,transform:'scale(1)'}],225)
 }
 function display(){
   const r=room(),list=r?.messages||[]
   records=archive.concat(list)
   const sig=JSON.stringify(records.map(m=>[m.id,m.text,m.file,m.deleted,m.edited]))
   if(sig!==lastBatch){lastBatch=sig;library.update(records)}
 }
 async function loadOlder(rid,cursor,key){
   const notice=$('.profileLibraryNotice')
   notice.textContent='Загружаем историю…'
   try{
     while(key===token&&page&&cursor){
       const older=await service.history(rid,cursor)
       if(!page||key!==token||room()?.id!==rid)return
       const pageItems=older.filter(m=>m.id<cursor)
       if(!pageItems.length)break
       archive=pageItems.concat(archive)
       cursor=pageItems[0].id
       if(older.length<100)break
       if(archive.length%500===0)display()
       await new Promise(resolve=>setTimeout(resolve,35))
     }
     if(page&&key===token)notice.textContent=''
   }catch(e){
     if(page&&key===token){
       if([401,403,404].includes(e.status)){release();fail(e);return}
       notice.innerHTML=control('retry','Загрузить ещё','Не удалось загрузить историю · Повторить')
     }
   }finally{
     if(page&&key===token){display()}
   }
 }
 function update(){
   if(!page)return
   if(!person()||data().me!==actor){release();return}
   const r=room(),first=r?.messages[0]?.id
   const key=JSON.stringify([r?.id,r?.historyRev,r?.since?.[actor],first])
   renderActions()
   if(version!==key){
     const n=++token;archive=[];version=key
     $('.profileLibraryNotice').textContent=''
     display()
     if(service.history&&r?.messages.length>=100)loadOlder(r.id,first,n)
   }else display()
 }
 function go(mid){
   if(mid&&!records.some(m=>m.id===mid&&!m.deleted))return hint('Сообщение недоступно')
   const id=uid,rid=room()?.id
   release()
   openThread(id,rid,mid).catch(fail)
 }
 async function action(key,button){
   if(!page||actionBusy)return
   const gen=session,user=person(),r=room()
   switch(key){
    case 'back':back();return
    case 'edit':editContact();return
    case 'save':editor?.form.requestSubmit();return
    case 'message':go();return
    case 'more':pop('more');return
    case 'cancel':dismiss();return
    case 'search':
      if(!r||r.hidden)return hint('В этом чате пока нет сообщений')
      return searchThread(r,user,()=>release(true))
    case 'retry':version='';update();return
    case 'themes':return themePicker(r?.hidden?null:r,user,()=>release(true,true))
    case 'clear':pop('clear');return
    case 'audio':case 'video':
      if(!canCall(uid,key))return
      library.pause();await dial(uid,key);return
    case 'staffCode':case 'username':{
      const value=key==='staffCode'?String(user.staffCode??''):user.username?'@'+user.username.replace(/^@/,''):''
      $('.profileHint').hidden=true
      return copyText(button,value,hint)
    }
    case 'confirmClear':{
      if(!r||layer!=='clear'||!before)return
      actionBusy=true
      try{
        await clearThread(r.id,before)
        if(page&&gen===session){
          dismiss();update()
          hint('История очищена только у вас')
        }
      }finally{if(session===gen)actionBusy=false}
    }
   }
 }
 function edge(el){
   let drag
   el.onpointerdown=e=>{
     if(e.isPrimary&&e.button===0&&!editor&&!layer&&!$('.shViewer')&&e.clientX-el.getBoundingClientRect().left<25&&!e.target.closest('button,input,video,a'))drag={id:e.pointerId,x:e.clientX,y:e.clientY}
   }
   el.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y
     if(!drag.start&&Math.abs(dy)>7&&Math.abs(dy)>dx){drag=null;return}
     if(!drag.start&&dx>7){drag.start=true;el.setPointerCapture(e.pointerId)}
     if(drag.start){drag.distance=Math.max(0,dx);el.style.transform='translateX('+drag.distance+'px)'}
   }
   el.onpointerup=el.onpointercancel=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const d=drag;drag=null
     if(!d.start)return
     el.style.transform=''
     if(e.type==='pointerup'&&d.distance>=Math.min(el.clientWidth*.24,104)){
       const pos='translateX('+d.distance+'px)'
       el.style.transform=pos
       release(true)
     }else motion(el,[{transform:'translateX('+d.distance+'px)'},{transform:'none'}],210)
   }
 }
 function open(id,fromThread=false,source=focusedNode()){
   if(!data()?.users.some(u=>u.id===id)||data().me===id)return
   const base=root.querySelector('.layout'),directory=base.dataset.view==='contacts'
   const replacing=!!page
   if(replacing){
     if(!directory||actionBusy||!base.querySelector('.hubDetail').clientWidth)return
     if(uid===id)return
     release()
   }
   actor=data().me;uid=id;fromChat=fromThread;session++;origin=source
   // The sidebar and the dock remain usable while this detail is visible.
   if(!directory){
     covered=base.querySelector('.groupProfile:not([inert])')||base.querySelector('main')
     covered.inert=true
   }
   const el=page=document.createElement('section')
   el.className='profileScreen';el.setAttribute('aria-label','Профиль сотрудника')
   el.innerHTML=`<div class="profileScroll"><div class="profileWrap">
      <div class="hubProfile"><div class="profilePhoto"><div class="personPhoto"></div></div><h2 class="profileName"></h2><div class="profileSeen"></div>
      <div class="profileActions"></div></div>
      <div class="profileData"></div><div class="profileLibraryNotice" role="status"></div>
      <div class="personLibrary"></div></div></div>
      ${control('back','Назад',icon('ChevronLeft',25),'profileBack glass',fromThread?'':'data-action="contactBack"')}
      ${control('edit','Править','Править','profileEdit gpTextButton glass')}
      <div class="profileShade" hidden></div><div class="profileHint" role="status" hidden></div>`
   root.append(el)
   if(directory){
     el.classList.add('directoryProfile')
     el.tabIndex=-1
     select(id,origin,el)
   }
   el.onclick=e=>{
     const node=e.target.closest('[data-profile]')
     if(e.target===$('.profileShade')&&!actionBusy)dismiss()
     if(!node)return
     e.stopPropagation()
     action(node.dataset.profile,node).catch(err=>{if(page)hint(err?.message||'Действие недоступно')})
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();back()}}
   edge(el)
   library=wireShared({el:$('.personLibrary'),service,icon,esc,btn,day,now,bytes,duration,type,jump:go,fail:e=>hint(/[а-яё]/i.test(e?.message||'')?e.message:'Не удалось открыть вложение'),haptic,playback,roomId:()=>room()?.id,allowExternal})
   update()
   $('.profileBack').focus({preventScroll:true})
   if(!replacing)motion(el,[{transform:'translateX(100%)'},{transform:'none'}],290)
 }
 signal.addEventListener('abort',()=>release(),{once:true})
 return {open,back,active,update,release,renderActions,pause:()=>library?.pause()}
}


// A detail page over the mounted thread. The inbox and its dock remain interactive.
function wireGroupProfile({root,signal,room,getData,get,esc,icon,btn,ava,face,role,lastSeen,members,
  service,summary,day,now,motion,haptic,fail,onReturn,closeEditor}){
 const base=root.querySelector('.layout'),main=base.querySelector('main')
 let current,exiting
 const active=()=>!!current
 const $=sel=>current?.page.querySelector(sel)
 const focus=el=>el?.focus({preventScroll:true})
 const valid=s=>s===current&&room()?.id===s.rid&&getData().me===s.me&&room().members.includes(s.me)&&!room().hidden
 const change=(node,html)=>{
   if(node._html===html)return
   const focused=node.contains(focusedNode())&&focusedNode().dataset.action
   node.innerHTML=node._html=html
   if(focused)focus([...node.querySelectorAll('button')].find(b=>b.dataset.action===focused))
 }
 function release(animate=false){
   exiting?.finish()
   if(!current)return
   const s=current,{page}=s
   current=null
   s.tabs?.abort()
   s.events.abort()
   page.inert=true
   if(!base.querySelector('.overlay:not([hidden])'))main.inert=false
   const done=()=>{
     page.remove()
     if(exiting?.page!==page)return
     exiting=null
     if(!current&&animate&&!signal.aborted){
       if(!base.contains(focusedNode()))focus(main.querySelector('[data-action="'+s.origin+'"]'))
       onReturn()
     }
   }
   exiting={page,finish:done}
   const animation=animate&&motion(page,[{transform:getComputedStyle(page).transform},{transform:'translateX(100%)'}],285,{easing:'cubic-bezier(.27,.64,.34,1)'})
   if(animation)return animation.finished.then(done,done)
   done()
 }
 function dismissMenu(restore=false){
   const menu=$('.gpMenu')
   if(!menu||menu.hidden)return false
   menu.hidden=true
   const trigger=$('[data-action=groupMore]')
   trigger.setAttribute('aria-expanded','false')
   if(restore)focus(trigger)
   return true
 }
 function more(){
   if(!current||dismissMenu(true))return
   const r=room(),menu=$('.gpMenu'),anchor=$('[data-action=groupMore]')
   const action=(act,glyph,label,cls='')=>btn(act,label,icon(glyph,19)+label,cls)
   const alert='<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><path d="M12 7v5m0 4h.01"/></svg>'
   menu.innerHTML=(r.owner===current.me?action('add','UserRoundPlus','Добавить участников')+
     action('groupTheme','Images','Тема чата'):'')+btn('reportGroup','Пожаловаться',alert+'Пожаловаться')+
     action('leave','LogOut','Выйти из группы','gpDanger')
   menu.hidden=false
   anchor.setAttribute('aria-expanded','true')
   const rect=current.page.getBoundingClientRect(),at=anchor.getBoundingClientRect()
   const x=Math.min(rect.width-menu.offsetWidth-12,at.left-rect.left+anchor.offsetWidth/2)
   const y=Math.min(rect.height-menu.offsetHeight-12,at.top-rect.top+48)
   menu.style.left=Math.max(12,x)+'px';menu.style.top=Math.max(12,y)+'px'
   menu.style.transformOrigin=(at.left-rect.left+anchor.offsetWidth/2-x)+'px 0'
   focus(menu.querySelector('button'))
   motion(menu,[{transform:'scale(.88)',opacity:.3},{transform:'scale(1)',opacity:1}],175)
 }
 function editing(){return !!current&&(!!current.draft||!$('.gpEditor').hidden)}
 function edit(label,html){
   dismissMenu()
   const el=$('.gpEditor')
   el.getAnimations().forEach(a=>a.cancel())
   el.innerHTML='<div class="gpForm"><div class="gpBar">'+btn('close','Назад',icon('ChevronLeft',23),'ic gpGlass')+
    '<h2>'+esc(label)+'</h2></div>'+html+'</div>'
   el.inert=el.hidden=false
   $('.gpBase').inert=true
   focus(el.querySelector('input,textarea')||el.querySelector('button'))
   motion(el,[{transform:'translateX(100%)'},{transform:'none'}],255)
 }
 function changes(){
   const s=current,d=s?.draft
   if(!d||!valid(s)||room().owner!==s.me||d.loading)return null
   const name=d.field.value.trim()
   if(!name||name.length>d.field.maxLength)return null
   if(d.picture!==d.original)return {name,picture:d.picture}
   return name===d.name?null:{name}
 }
 // The owner changes the existing profile in place. Only secondary tasks use gpEditor.
 function editMode(on){
   const cancel=$('.gpBack'),done=$('.gpEditAction button')
   $('.gpBase').classList.toggle('gpEditing',on)
   $('.gpDetails').hidden=on
   cancel.dataset.action=on?'close':'groupBack'
   cancel.setAttribute('aria-label',on?'Отмена':'Назад в чат')
   cancel.classList.toggle('ic',!on)
   cancel.classList.toggle('gpTextButton',on)
   cancel.innerHTML=on?'Отмена':icon('ChevronLeft',24)
   if(!done)return
   done.dataset.action=on?'setname':'rename'
   done.textContent=on?'Готово':'Править'
   done.setAttribute('aria-label',done.textContent)
   done.disabled=false
 }
 function editGroup(){
   const s=current
   if(!s||!valid(s)||room().owner!==s.me||editing())return
   const r=room()
   dismissMenu()
   const top=$('.gpScroll').scrollTop
   editMode(true)
   $('.gpPictureArea').insertAdjacentHTML('beforeend',
     '<div class="gpPhotoControls">'+
       '<button type="button" class="gpChoosePhoto gpCamera" aria-label="Выбрать фото группы">'+icon('Camera',32)+'</button>'+
       '<input type="file" accept="image/*" aria-label="Фотография группы" hidden>'+
       '<button type="button" class="gpClearPhoto ic glass" aria-label="Удалить фото группы" hidden>'+icon('Trash2',20)+'</button>'+
     '</div>')
   $('.gpPictureArea').insertAdjacentHTML('afterend',
     '<div class="gpEditGroup"><div class="gpPhotoStatus" role="status" hidden></div>'+
     '<label class="gpNameField"><span>Название группы</span>'+
       '<input class="gname" aria-label="Название группы" maxlength="80" autocomplete="off" enterkeyhint="done" value="'+esc(r.name)+'">'+
       '<small aria-hidden="true"></small></label></div>')
   const field=$('.gpEditGroup .gname'),file=$('.gpPictureArea input'),save=$('[data-action=setname]')
   const choose=$('.gpChoosePhoto'),remove=$('.gpClearPhoto'),status=$('.gpPhotoStatus')
   const d=s.draft={field,top,name:r.name,original:r.picture||'',picture:r.picture||'',loading:false}
   const live=()=>valid(s)&&s.draft===d&&room().owner===s.me
   function render(error=''){
     if(!live())return
     const name=field.value.trim()||d.name
     change($('.gpPhoto'),face({...room(),name,picture:d.picture},108))
     $('.gpNameField small').textContent=field.value.length+' / '+field.maxLength
     choose.disabled=remove.disabled=d.loading
     remove.hidden=!d.picture
     status.textContent=d.loading?'Подготовка фото…':error
     status.hidden=!status.textContent
     save.disabled=!changes()
   }
   field.oninput=()=>render()
   field.onkeydown=e=>{
     if(e.key==='Enter'&&!e.isComposing){e.preventDefault();save.click()}
   }
   choose.onclick=()=>file.click()
   remove.onclick=()=>{d.picture='';render();focus(choose)}
   file.onchange=async()=>{
     const [picture]=file.files
     file.value=''
     if(!picture||d.loading||!live())return
     d.loading=true;render()
     let error=''
     try{d.picture=await profilePicture(picture)}
     catch(e){error=e.message||'Не удалось открыть фото. Выберите другое изображение.'}
     d.loading=false
     // The owner may have left or switched rooms while the photo was decoding.
     render(error)
   }
   render()
 }
 function restore(){
   if(!editing())return
   const s=current
   if(s.draft){
     const {top}=s.draft
     s.draft=null
     $('.gpPhotoControls').remove()
     $('.gpEditGroup').remove()
     editMode(false)
     change($('.gpPhoto'),face(room(),108))
     $('.gpScroll').scrollTop=top
     focus($('.gpEditAction button')||$('.gpBack'))
     return
   }
   const el=$('.gpEditor')
   el.inert=el.hidden=true
   el.replaceChildren()
   $('.gpBase').inert=false
   focus($('[data-action=groupMore]'))
 }
 function back(){
   if(!current)return false
   if(editing())closeEditor()
   else if(!dismissMenu(true))release(true)
   return true
 }
 function member(id,waiting=false){
   const u=get(id),r=room(),self=id===current.me,creator=id===r.owner
   const status=waiting?'Ждём ответа':self?'Вы':lastSeen(u)
   const copy=ava(u,40)+'<span class="col"><b class="ell">'+esc(u.name)+'</b><small class="ell">'+
     '<span class="gpRole">'+esc(role(u))+(status?' · ':'')+'</span>'+
     (status?'<span class="'+(u.online&&!waiting&&!self?'gpOnline':!self?'gpSeen':'')+'">'+esc(status)+'</span>':'')+'</small></span>'
   const tool=waiting?'revoke:':'kick:',label=waiting?'Отозвать приглашение · ':'Исключить · '
   const aside=creator?'<span class="gpOwner">Создатель</span>':r.owner===current.me&&!self?
     btn(tool+id,label+u.name,icon(waiting?'X':'UserRoundMinus',18),'ic gpRemove'):''
   return '<div class="member">'+(self?'<div class="gpMember">'+copy+'</div>':
    btn('dm:'+id,'Написать · '+u.name,copy,'gpMember'))+aside+'</div>'
 }
 const box=content=>'<div class="gpList">'+content+'</div>'
 function people(r){
   let html=box(r.members.map(id=>member(id)).join(''))
   if(r.owner===current.me&&r.pending?.length)html+='<h3>Приглашены</h3>'+box(r.pending.map(id=>member(id,true)).join(''))
   return html
 }
 function resource(m,urls){
   const text=String(m.text||m.caption||m.file?.caption||'').replace(/https?:\/\/\S+/gi,'').trim()
   const title=urls?urls[0].hostname.replace(/^www\./,''):summary(m)
   const sub=urls&&text?text:get(m.author).name+' · '+day(m.ts)+' в '+now(m.ts)
   const letter=urls?esc(Array.from(title)[0]?.toUpperCase()):icon('Paperclip',18)
   const links=urls?urls.map(u=>'<a class="ell cursor-interaction" rel="noopener noreferrer" target="_blank" referrerpolicy="no-referrer" href="'+esc(u.href)+'">'+esc(u.href)+'</a>').join(''):''
   return '<div class="gpResource">'+btn('jump:'+m.id,'К сообщению · '+title,
     '<span class="gpLetter">'+letter+'</span><span class="col"><b class="ell">'+esc(title)+'</b><small class="ell">'+esc(sub)+'</small></span>'+icon('ChevronRight',16))+
     links+'</div>'
 }
 function panels(){
   const s=current,r=room()
   const records=s.older.concat(r.messages).filter(m=>!m.deleted&&m.id>(r.since?.[s.me]||0))
   const files=records.filter(m=>m.file)
   const names=files.length?['Участники','Ссылки','Вложения']:['Участники','Ссылки']
   if(names.length!==s.count){
     s.tabs?.abort()
     s.tabs=new AbortController()
     s.count=names.length
     if(s.index>=names.length)s.index=0
     const rail=$('.gpTabs')
     rail.style.setProperty('--count',names.length)
     rail.innerHTML='<i class="tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
       names.map((name,i)=>btn('groupTab:'+i,name,name,'','role="tab"')).join('')+'</div>'
     s.lens=wireTabLens({nav:rail,signal:s.tabs.signal,haptic,initial:s.index,scrollable:true})
     s.lens.select(s.index,false)
   }
   const buttons=$('.gpTabs').querySelectorAll('button')
   buttons.forEach((b,i)=>{b.setAttribute('aria-selected',i===s.index);b.tabIndex=i===s.index?0:-1})
   const body=$('.gpBody')
   body.setAttribute('aria-label',names[s.index])
   if(!s.index){change(body,people(r));return}
   const rows=s.index===2?files.reverse().map(m=>resource(m)):records.reverse().flatMap(m=>{
     const urls=messageLinks(m)
     return urls.length?[resource(m,urls)]:[]
   })
   const status=s.failed?btn('groupRetry','Загрузить ещё','Повторить загрузку','gpRetry'):s.loading?'Загружаем историю…':!rows.length?'В чате пока нет ссылок':''
   change(body,(rows.length?box(rows.join('')):'')+(status?'<div class="gpStatus" role="status">'+status+'</div>':''))
 }
 // Fetch older visible messages on demand. A changed history revision,
 // account, room or membership invalidates both the page and the cursor.
 async function load(s){
   if(s.loading||!s.cursor||s.failed)return
   const version=s.version
   s.loading=true;panels()
   try{
     while(s.cursor){
       const cursor=s.cursor,items=await service.history(s.rid,cursor)
       if(!valid(s)||s.version!==version)return
       const older=items.filter(m=>m.id<cursor)
       s.older=older.concat(s.older)
       s.cursor=older.length>=100?older[0].id:null
       if(s.older.length%500===0)panels()
       if(s.cursor)await new Promise(resolve=>setTimeout(resolve,30))
     }
   }catch(error){
     if(!valid(s)||s.version!==version)return
     if([401,403,404].includes(error.status)){release();fail(error);return}
     s.failed=true
   }finally{
     if(valid(s)&&s.version===version){s.loading=false;panels()}
   }
 }
 function update(){
   const s=current
   if(!s)return
   if(!valid(s)){release();return}
   const r=room()
   if(s.owner!==r.owner){
     s.owner=r.owner;dismissMenu()
     change($('.gpEditAction'),s.owner===s.me?btn('rename','Править','Править','gpTextButton glass'):'')
     if(s.draft&&s.owner!==s.me)closeEditor()
   }
   if(!s.draft)change($('.gpPhoto'),face(r,108))
   $('.gpName').textContent=r.name
   const count=r.members.filter(id=>get(id).online).length
   $('.gpStatusLine').textContent=members(r.members.length)+(count?' · в сети '+count:'')
   const mute=$('[data-action=groupMute]')
   mute.setAttribute('aria-pressed',String(!!r.muted))
   mute.setAttribute('aria-label',r.muted?'Включить уведомления':'Отключить уведомления')
   change(mute,round(r.muted?'BellOff':'Bell',r.muted?'Вкл. звук':'Без звука'))
   const version=JSON.stringify([r.historyRev,r.since?.[s.me],r.messages[0]?.id])
   if(s.version!==version){
     s.version=version;s.older=[];s.failed=false;s.loading=false
     s.cursor=service.history&&r.messages.length>=100?r.messages[0].id:null
   }
   panels()
   if(s.index)load(s)
 }
 function tab(index){
   const s=current
   if(!s||index<0||index>=s.count||index===s.index)return
   s.index=index
   s.lens.select(index,true)
   panels()
   if(index)load(s)
   motion($('.gpBody'),[{opacity:.68},{opacity:1}],145)
 }
 function edge(page){
   let drag
   page.onpointerdown=e=>{
     if(e.isPrimary&&e.button===0&&!e.target.closest('button,input,textarea,a,.gpMenu,.gpTabs')&&e.clientX-page.getBoundingClientRect().left<26)
       drag={id:e.pointerId,x:e.clientX,y:e.clientY,node:current.draft?null:editing()?$('.gpEditor'):page}
   }
   page.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y
     if(!drag.start&&Math.abs(dy)>7&&Math.abs(dy)>=dx){drag=null;return}
     if(!drag.start&&dx>7){drag.start=true;page.setPointerCapture(e.pointerId)}
     if(drag.start){drag.distance=Math.max(0,dx);if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'}
   }
   page.onpointerup=page.onpointercancel=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const d=drag;drag=null
     if(!d.start)return
     if(e.type==='pointerup'&&d.distance>=Math.min(page.clientWidth*.24,104)){
       back()
       if(d.node&&d.node!==page)d.node.style.transform=''
     }else if(d.node){
       const start=d.node.style.transform
       d.node.style.transform=''
       motion(d.node,[{transform:start},{transform:'none'}],200)
     }
   }
 }
 const round=(glyph,label)=>'<span class="gpGlass">'+icon(glyph,23)+'</span>'+label
 function open(origin){
   if(current)return
   release()
   const page=document.createElement('section')
   const s=current={page,rid:room().id,me:getData().me,index:0,origin:origin?.dataset.action||'info',events:new AbortController()}
   page.className='groupProfile'
   page.setAttribute('aria-label','Сведения о группе')
   page.innerHTML='<div class="gpBase"><div class="gpScroll"><div class="gpWrap">'+
     '<div class="gpPictureArea"><div class="gpPhoto"></div></div><div class="gpDetails"><h2 class="gpName"></h2><p class="gpStatusLine"></p>'+
     '<div class="gpActions">'+btn('groupMute','Уведомления','')+btn('threadSearch','Поиск в этом чате',round('Search','Поиск'))+
     btn('groupMore','Ещё',round('Ellipsis','Ещё'),'','aria-expanded="false"')+'</div>'+
     '<div class="gpTabs gpGlass" role="tablist" aria-label="Информация о группе"></div><div class="gpBody" role="tabpanel"></div></div></div></div>'+
     btn('groupBack','Назад в чат',icon('ChevronLeft',24),'ic gpBack gpGlass')+
     '<div class="gpEditAction"></div><div class="gpMenu gpGlass" role="group" aria-label="Ещё" hidden></div></div><div class="gpEditor" hidden></div>'
   base.append(page);main.inert=true
   const opts={signal:s.events.signal}
   root.addEventListener('pointerdown',e=>{if(!e.target.closest('.gpMenu,[data-action=groupMore]'))dismissMenu()},opts)
   page.addEventListener('focusout',e=>{if(e.relatedTarget&&!e.relatedTarget.closest('.gpMenu,[data-action=groupMore]'))dismissMenu()},opts)
   $('.gpScroll').onscroll=()=>dismissMenu()
   $('.gpTabs').onkeydown=e=>{
     if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
     e.preventDefault()
     tab(e.key==='Home'?0:e.key==='End'?s.count-1:(s.index+(e.key==='ArrowRight'?1:-1)+s.count)%s.count)
     focus($('.gpTabs [aria-selected=true]'))
   }
   edge(page)
   update()
   focus($('.gpBack'))
   motion(page,[{transform:'translateX(100%)'},{transform:'none'}],320)
 }
 signal.addEventListener('abort',()=>release(),{once:true})
 return {active,open,update,edit,editGroup,changes,editing,restore,release,more,dismissMenu,back,tab,
   retry(){if(current){current.failed=false;load(current)}}}
}

// A small refraction map for the raised capsule. Only the curved rim bends
// the actual tab artwork. Reuse both textures until the bar changes size.
function makeTabOptics(nav,lens,strip){
 const rim=lens.querySelector('canvas'),field=document.createElement('canvas')
 // Separate warm/cool rays slightly, then mask the result by the rim's
 // alpha. Neither the text centres nor the rest of the bar are resampled.
 const id='amt-glass-'+Math.random().toString(36).slice(2)
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
 svg.setAttribute('aria-hidden','true')
 svg.setAttribute('width',0);svg.setAttribute('height',0)
 svg.style.cssText='position:absolute;pointer-events:none'
 svg.innerHTML='<defs><filter id="'+id+'" color-interpolation-filters="sRGB" x="-10%" y="-30%" width="120%" height="160%" primitiveUnits="userSpaceOnUse">'+
   '<feFlood flood-color="#808080" result="flat"/><feImage preserveAspectRatio="none" result="lens"/>'+
   '<feComposite in="lens" in2="flat" operator="over" result="normal"/>'+
   '<feDisplacementMap in="SourceGraphic" in2="normal" xChannelSelector="R" yChannelSelector="G" scale="14" result="warm"/>'+
   '<feDisplacementMap in="SourceGraphic" in2="normal" xChannelSelector="R" yChannelSelector="G" scale="11" result="cool"/>'+
   '<feColorMatrix in="warm" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r"/>'+
   '<feColorMatrix in="cool" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0" result="gb"/>'+
   '<feBlend mode="screen" in="r" in2="gb"/><feGaussianBlur stdDeviation=".38" result="glass"/>'+
   '<feComposite in="glass" in2="lens" operator="in" result="edge"/>'+
   '<feComposite in="SourceGraphic" in2="lens" operator="out" result="plain"/>'+
   '<feComposite in="plain" in2="edge" operator="over"/></filter></defs>'
 nav.append(svg)
 const map=svg.querySelector('feImage'),bends=svg.querySelectorAll('feDisplacementMap')
 let key='',width=0,height=0,available=false
 const bell=x=>Math.exp(-x*x)
 function prepare(w,h,relief){
   width=w;height=h
   const size=Math.round(w)+'/'+h
   if(size===key)return
   key=size;available=false
   const context=rim.getContext('2d'),texture=field.getContext('2d')
   if(!context||!texture||!map||bends.length!==2)return
   // Distances are in CSS pixels, even on high density displays.
   const W=rim.width=field.width=Math.round((w+16*relief)*3)
   const H=rim.height=field.height=Math.round((h+12*relief)*3)
   const ink=context.createImageData(W,H),normal=texture.createImageData(W,H)
   for(let j=0;j<H;j++)for(let i=0;i<W;i++){
     const x=(i+.5-W/2)/3,y=(j+.5-H/2)/3,r=H/6
     const dx=Math.sign(x)*Math.max(0,Math.abs(x)-(W-H)/6)
     const length=Math.hypot(dx,y),d=(r-length)/relief
     if(d<0||d>12)continue
     const nx=dx/length,ny=y/length,k=(j*W+i)*4
     // Follow the inward normal. The bevel has its strongest curvature
     // just inside the perimeter, flattening out before the label.
     const slope=Math.max(0,(11.5-d)/10)**1.17
     const shift=116*Math.min(1,d/1.5)*slope*(.62+.38*Math.abs(ny))
     normal.data[k]=128-nx*shift;normal.data[k+1]=128-ny*shift
     normal.data[k+3]=255*Math.min(1,d*2,(12-d)*.27)
     const vertical=Math.abs(ny)
     const shoulder=bell((Math.abs(nx)-.39)/.33)
     const glint=bell((d-.75)/.58)*(.58+.42*vertical)
     const dark=bell((d-2.8)/2.55)*Math.pow(vertical,6)
     const inner=bell((d-5.7)/1.08)*(.47+vertical*.53)
     // A narrow dispersion fringe at the turn from the flat to the arc.
     const prism=.73*shoulder*bell((d-3.1)/2.55)
     const light=glint*143+inner*45
     ink.data[k]=light+prism*123*bell((d-2)/1.3)
     ink.data[k+1]=light+prism*106*bell((d-3.35)/1.28)
     ink.data[k+2]=light+prism*154*bell((d-4.6)/1.42)
     ink.data[k+3]=255*Math.min(1,d*3)*(.62*bell((d-.9)/.95)+.84*dark+.28*inner+.4*prism+.32*bell((d-1.9)/2.2))
   }
   context.putImageData(ink,0,0)
   texture.putImageData(normal,0,0)
   // Some embedded browsers disable canvas export. Keep the drawn rim
   // and the unfiltered buttons in that case.
   try{map.setAttribute('href',field.toDataURL());available=true}catch{}
 }
 let previous
 function paint(cx,y,sx,sy,amount){
   if(!available||amount<.04){
     strip.style.removeProperty('filter')
     return
   }
   map.setAttribute('x',cx-width*sx/2)
   map.setAttribute('y',y+(1-sy)*height/2)
   map.setAttribute('width',width*sx)
   map.setAttribute('height',height*sy)
   if(amount!==previous){
     bends[0].setAttribute('scale',String(17.75*amount))
     bends[1].setAttribute('scale',String(13.5*amount))
     previous=amount
   }
   strip.style.filter='url(#'+id+')'
 }
 return {prepare,paint}
}

// A drag previews the target. Commit once on release through the original
// button, keeping all navigation guards and host callbacks in one place.
function wireTabLens({nav,signal,haptic,initial=1,scrollable=false,variable=false}){
 const strip=nav.querySelector('.tabItems'),lens=nav.querySelector('.tabLens')
 let buttons=Array.from(strip.querySelectorAll('button')),last=buttons.length-1,slots
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const opaque=matchMedia('(prefers-reduced-transparency: reduce), (prefers-contrast: more)')
 const optics=makeTabOptics(nav,lens,strip)
 const on=(el,key,fn,opts)=>el.addEventListener(key,fn,{...opts,signal})
 const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n))
 const isDock=nav.classList.contains('hubTabs')
 let active=initial,position=initial,lift=0,press=0,tilt=0,stretch=0,slot=1,high=1,relief=1,trackWidth=0
 let drag,frame=0,block=false,dock,scrubbing=false
 const stop=()=>{cancelAnimationFrame(frame);frame=0}
 function target(index){
   buttons.forEach((b,i)=>b.classList.toggle('isTarget',i===index))
 }
 // Folders have intrinsic widths, badges and a mutable order. Sample their
 // actual slots once per gesture and interpolate both edges between neighbours.
 function span(index){
   if(!slots)return {cx:(index+.5)*slot,w:slot}
   const i=clamp(Math.floor(index),0,last),a=slots[i],b=slots[i+1]||a
   const t=index-i
   return {cx:a.cx+(b.cx-a.cx)*t,w:a.w+(b.w-a.w)*t}
 }
 function indexAt(x){
   const i=slots.findIndex(s=>x<s.cx)
   if(i<0)return last
   if(!i)return 0
   return i-1+(x-slots[i-1].cx)/(slots[i].cx-slots[i-1].cx)
 }
 function draw(){
   const intensity=opaque.matches||reduced.matches?0:lift
   const {cx,w}=span(position)
   // The leading edge stops against the inner rim. Excess travel squeezes
   // the capsule horizontally and rounds its shoulders before it settles.
   const grow=(12+w*stretch)*intensity*relief
   const gap=isDock?2.65:1.75
   const contact=intensity?Math.max(0,(w+grow)/2-Math.min(cx,trackWidth-cx)-gap):0
   const width=w+grow-Math.min(.14*w,contact*1.35)
   const center=intensity?clamp(cx,width/2-gap,trackWidth-width/2+gap):cx
   // A tap travels inside the rail. Only sustained contact can lift the
   // top and bottom above it. Keep the horizontal stops independent.
   const raised=intensity*press
   const limit=gap+raised*(isDock?5.35:3.25)
   const rise=clamp((gap*.76-stretch*high*.23)*intensity+contact*.09+raised*(isDock?5.45:3.2),0,limit)
   const y=clamp(tilt*intensity,rise-limit,limit-rise)
   nav.classList.toggle('isRaised',raised>0)
   const sx=width/w,sy=1+rise*2/high
   if(variable)lens.style.width=w+'px'
   const x=variable?(center-w/2)+'px':(position+(center-cx)/w)*100+'%'
   lens.style.transform='translate3d('+x+','+y+'px,0) scale('+sx+','+sy+')'
   lens.style.setProperty('--lift',intensity)
   lens.style.setProperty('--shine',clamp(50+(position/Math.max(1,last)-.5)*50+tilt*7,6,94)+'%')
   optics.paint(center,y,sx*w/slot,sy,intensity*relief)
 }
 function measure(){
   const rect=strip.getBoundingClientRect()
   if(!rect.width||!rect.height)return false
   if(variable){
     buttons=Array.from(strip.querySelectorAll('button'))
     last=buttons.length-1
     if(last<0)return false
     slots=buttons.map(b=>{
       const r=b.getBoundingClientRect()
       return {cx:r.left-rect.left+r.width/2,w:r.width}
     })
   }
   trackWidth=rect.width;slot=trackWidth/buttons.length;high=rect.height
   // The shorter journal and folder controls need a narrower glass rim.
   relief=Math.min(1,high/48)
   if(!opaque.matches&&!reduced.matches)optics.prepare(slot,high,relief)
   return rect
 }
 function rest(){
   stop();scrubbing=false;position=active;lift=press=stretch=tilt=0
   nav.classList.remove('isLifting','isTravelling')
   target(-1);draw()
 }
 function settle(travel){
   stop()
   nav.classList.remove('isLifting')
   target(-1)
   if(reduced.matches||!measure())return rest()
   nav.classList.add('isTravelling')
   const from=position,up=lift,pressure=press,skew=stretch,dy=tilt
   const start=performance.now(),duration=travel?466:351
   function tick(now){
     const t=clamp((now-start)/duration,0,1)
     if(t>=1)return rest()
     const spring=Math.exp(-6.3*t)*(Math.cos(6.7*t)+.94*Math.sin(6.7*t))
     position=active+(from-active)*spring
     const lower=clamp((t-(travel ? .42 : .1))/(travel ? .58 : .9),0,1)
     const rise=travel?1-Math.pow(1-Math.min(1,t/.30),3):0
     lift=(up+(1-up)*rise)*(1-lower*lower*(3-2*lower))
     stretch=skew*(1-t)**3+(travel ? .067 : 0)*Math.sin(t*2*Math.PI)*(1-t)
     press=pressure*(1-t*t*(3-2*t))
     tilt=dy*(1-t)**3
     draw()
     frame=requestAnimationFrame(tick)
   }
   frame=requestAnimationFrame(tick)
 }
 // Pulling the list slides the resting selection. Only a press on the
 // rail itself can lift the glass or apply its optical filter.
 function scrub(delta,pageAnimation){
   if(reduced.matches||drag)return
   if(!scrubbing){
     if(!measure())return
     rest()
     scrubbing=true
   }
   position=clamp(active+delta,0,last)
   draw()
   if(!pageAnimation)return
   // The page and the thumb finish together, including variable-width
   // labels. Start both animations in the same frame with identical timing.
   const pose=()=>({transform:lens.style.transform,width:lens.style.width})
   const from=pose()
   rest()
   return lens.animate([from,pose()],pageAnimation.effect.getTiming())
 }
 function restore(){
   if(scrubbing)rest()
 }
 // Only an externally mounted journal can change the dock position.
 function select(index,animate,before){
   if(drag){block=true;drop()}
   dock?.cancel()
   if(before?.width&&!reduced.matches){
     const surface=nav.closest('.hubDock')||nav
     const after=surface.getBoundingClientRect()
     const dx=before.left-after.left+(before.width-after.width)/2
     if(after.width&&Math.abs(dx)>1){
       dock=surface.animate([
         {transform:'translateX(calc(-50% + '+dx+'px)) scaleX('+before.width/after.width+')'},
         {transform:'translateX(-50%)'}
       ],{duration:320,easing:'cubic-bezier(.19,.85,.25,1)'})
     }
   }
   const changed=active!==index
   active=index
   if(animate&&changed)settle(lift<.25)
   else{if(variable)measure();rest()}
 }
 function drop(){
   if(!drag)return
   const {pid,button,timer}=drag
   drag=null;clearTimeout(timer)
   if(button.hasPointerCapture(pid))button.releasePointerCapture(pid)
 }
 function cancel(){
   if(!drag)return
   block=true;drop();settle(false)
 }
 function liftOff(d){
   if(d!==drag||d.held)return
   stop()
   d.held=true;d.start=performance.now()
   d.from=position;d.up=lift;d.press=press
   nav.classList.remove('isTravelling')
   nav.classList.add('isLifting')
   target(d.index)
   haptic()
   follow()
 }
 function follow(){
   const d=drag
   if(!d?.held)return
   const t=reduced.matches?1:clamp((performance.now()-d.start)/156,0,1)
   const ease=1-(1-t)**3
   position=d.moved?d.x:d.from+(d.x-d.from)*ease
   lift=d.up+(1-d.up)*ease
   press=d.press+(1-d.press)*ease
   tilt=d.y
   stretch=reduced.matches?0:d.speed*Math.exp(-Math.max(0,performance.now()-d.time)/75)
   draw()
   frame=t<1||stretch>.001?requestAnimationFrame(follow):0
 }
 function down(e){
   if(e.button!==0||!e.isPrimary||drag||nav.closest('[inert]'))return
   block=false
   const button=e.target.closest('button')
   if(variable&&nav.classList.contains('canScroll'))return
   const rect=measure()
   if(!rect||!buttons.includes(button))return
   const index=buttons.indexOf(button)
   const d=drag={pid:e.pointerId,button,index,startX:e.clientX,startY:e.clientY,
     unit:rect.width/buttons.length,origin:index,x:index,y:0,speed:0,time:performance.now()}
   try{button.setPointerCapture(e.pointerId)}catch{drag=null;return}
   d.timer=setTimeout(()=>liftOff(d),105)
 }
 function move(e){
   const d=drag
   if(!d||e.pointerId!==d.pid)return
   const dx=e.clientX-d.startX,dy=e.clientY-d.startY
   if(!d.moved&&Math.abs(dx)<4&&Math.abs(dy)<7)return
   if(scrollable&&!d.moved&&Math.abs(dy)>Math.abs(dx))return cancel()
   d.moved=true
   const p=slots?indexAt(slots[d.origin].cx+dx):d.origin+dx/d.unit
   const x=clamp(p,0,last),idx=Math.round(x),now=performance.now()
   const speed=Math.min(.075,Math.abs(x-d.x)*d.unit/Math.max(8,now-d.time)*.062)
   d.speed=d.speed*.35+speed*.65
   d.time=now;d.x=x+.025*Math.tanh((p-x)*4);d.y=2.1*Math.tanh(dy/34)
   d.outside=Math.abs(dy)>high+20
   if(d.index!==idx){
     d.index=idx
     if(d.held){target(idx);haptic()}
   }
   if(!d.held)liftOff(d)
   else if(!frame)frame=requestAnimationFrame(follow)
 }
 function up(e){
   if(!drag||drag.pid!==e.pointerId)return
   move(e)
   const d=drag
   if(!d||!d.held){drop();return}
   // Suppress only the compatibility click. A new press clears this flag,
   // so quick taps and keyboard activation are never held up by a timer.
   block=true
   drop()
   if(!d.outside&&(d.index!==active||variable&&!d.moved)&&!nav.closest('[inert]'))buttons[d.index].click()
   if(nav.classList.contains('isLifting'))settle(false)
 }
 const reset=()=>{dock?.cancel();if(drag){block=true;drop()}rest()}
 on(nav,'pointerdown',down)
 on(nav,'pointermove',move)
 on(nav,'pointerup',up)
 on(nav,'pointercancel',e=>{if(e.pointerId===drag?.pid)cancel()})
 on(nav,'lostpointercapture',e=>{if(e.pointerId===drag?.pid)cancel()})
 on(nav,'contextmenu',e=>e.preventDefault())
 on(nav,'click',e=>{if(block&&e.detail){e.preventDefault();e.stopPropagation()}},{capture:true})
 on(window,'blur',cancel)
 on(window,'resize',reset)
 on(document,'visibilitychange',()=>{if(document.hidden)reset()})
 on(document,'keydown',e=>{if(drag&&e.key==='Escape'){e.preventDefault();e.stopPropagation();cancel()}},{capture:true})
 on(reduced,'change',reset)
 on(opaque,'change',reset)
 // Precompute once during an idle slice, leaving first press responsive.
 const warmup=window.requestIdleCallback?.(measure)
 signal.addEventListener('abort',()=>{
   window.cancelIdleCallback?.(warmup)
   reset()
 },{once:true})
 return {select,reset,scrub,restore}
}

// Directory, call journal and persistent tab bar. Rows reference staff IDs, never phone numbers.
function teamPlaceholder(icon,view){
 const chat=view==='chats'
 const glyph=chat?'ChatTab':view==='calls'?'PhoneTab':'BookTab'
 return '<div class="teamPlaceholder">'+icon(glyph,18)+(chat?'Выберите чат':'Выберите контакт')+'</div>'
}

function wireHub({root,host,exitButton,profile,dial,$,$$,btn,ib,ava,icon,esc,day,now,role,lastSeen,duration,match,empty,motion,getData,signal,showRoom,closeOverlay,haptic,announce}){
 const tabs=[['contacts','Контакты','BookTab'],['calls','Звонки','PhoneTab'],['chats','Чаты','ChatTab']]
 let view='calls',missed=false,search='',last='',displayed='',latest=null
 const layout=$('.layout'),pane=$('.hubPane'),nav=$('.hubTabs'),dock=$('.hubDock'),account=$('.accountDock'),detail=$('.hubDetail')
 let selected=null
 function markContact(){
   const previous=pane.querySelector('.hubPerson[aria-current=true]')
   const candidates=selected?$$('.hubPerson',pane).filter(el=>el.dataset.action==='contact:'+selected.id):[]
   const active=candidates.find(el=>el.dataset.call===selected?.stamp)
     ||candidates[0]
   if(active===previous)return
   previous?.removeAttribute('aria-current')
   active?.setAttribute('aria-current','true')
 }
 // Only lock the list when the detail actually covers it. The CSS
 // container query controls both layout and focus after a rotation.
 function resize(){
   settleSection()
   if(!selected)return
   const compact=!detail.clientWidth
   if(compact&&(dock.contains(focusedNode())||pane.contains(focusedNode()))){
     selected.screen.focus({preventScroll:true})
   }
   pane.inert=dock.inert=compact
 }
 function selectContact(id,origin,screen){
   selected=id?{id,stamp:origin?.dataset.call,screen}:null
   detail.inert=!!selected
   if(selected){
     detail.setAttribute('aria-hidden','true')
     resize()
   }else{
     pane.inert=dock.inert=false
     detail.removeAttribute('aria-hidden')
   }
   markContact()
 }
 let external,scroll={contacts:0,calls:0}
 nav.innerHTML='<i class="tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+tabs.map(([tab,name,glyph])=>btn('tab:'+tab,name,`<span class="tabIcon">${icon(glyph,25)}<b hidden></b></span>${name}`,'hubTab',`data-tab="${tab}"`)).join('')+'</div>'
 // The count and label stay fixed while individual shapes settle into place.
 const handset=$('[data-tab=calls] .tabIcon svg',nav)
 handset.insertAdjacentHTML('beforeend','<path opacity="0" d="M14 7q3 0 3 3"/><path opacity="0" d="M14 3q7 0 7 7"/>')
 function playIcon(tab){
   const svg=$('[data-tab="'+tab+'"] .tabIcon svg',nav)
   if(!svg)return
   for(const a of svg.getAnimations({subtree:true}))a.cancel()
   const [first,second,third]=$$('path,circle',svg)
   const bounce=(el,transform,delay=0)=>motion(el,{transform},375,{delay,easing:'ease-out'})
   if(tab==='calls'){
     bounce(first,['rotate(0)','rotate(-15deg)','rotate(10deg)','rotate(-6deg)','rotate(3deg)','rotate(0)'])
     for(const [i,wave] of [second,third].entries()){
       motion(wave,{opacity:[0,1,1,0],transform:['scale(.55)','scale(1.05)']},270,{delay:40+i*65,easing:'ease-out'})
     }
   }else if(tab==='contacts'){
     bounce(first,['translateY(0)','translateY(-2px)','translateY(.6px)','translateY(0)'])
     bounce(second,['scale(1)','scale(1.08,.87)','scale(.97,1.08)','scale(1)'])
     bounce(third,['translateX(0)','translateX(2px)','translateX(-.6px)','translateX(0)'],65)
   }else{
     bounce(first,['scale(1)','scale(.84)','scale(1.10)','scale(.97)','scale(1)'])
     bounce(second,['scale(1)','scale(.72)','scale(1.19)','scale(.95)','scale(1)'],60)
   }
 }
 const thumb=wireTabLens({nav,signal,haptic})
 // Keep both segments mounted while the list changes. Pointer capture, focus
 // and the optical map survive incoming calls and rapid changes of direction.
 const callFilter=document.createElement('div')
 callFilter.className='callFilter'
 callFilter.setAttribute('role','group')
 callFilter.setAttribute('aria-label','Показать звонки')
 callFilter.innerHTML='<i class="tabLens filterLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
   btn('filterLog:all','Все звонки','<span>Все</span>')+btn('filterLog:missed','Пропущенные','Пропущенные<b hidden></b>')+'</div>'
 const filterThumb=wireTabLens({nav:callFilter,signal,haptic,initial:0,scrollable:true})
 const segments=$$('button',callFilter),badge=$('b',callFilter)
 const callTop=document.createElement('div'),callRows=document.createElement('div')
 const micRow=document.createElement('div')
 micRow.className='micRow';micRow.hidden=true
 micRow.innerHTML=btn('micAccess','Разрешить микрофон',icon('Mic',20)+'<span>Разрешить микрофон</span>'+icon('ChevronRight',16),'micAsk glass')
 callTop.className='callTop'
 callTop.append(callFilter)
 callRows.className='callRows'
 let order='name'

 const enabled=(uid,kind='audio')=>!!(host.onCall&&host.canCall?.(uid,kind)&& (kind!=='video'||host.canVideo?.(uid)))
 const mark=(tab,n)=>{
   const badge=$('[data-tab="'+tab+'"] b',nav)
   if(!badge)return
   const value=n>999?'999+':String(n)
   if(badge.textContent!==value){badge.textContent=value;if(n>0)motion(badge,[{transform:'scale(.64)'},{transform:'scale(1.09)',offset:.7},{transform:'none'}],275)}
   badge.hidden=!(n>0)
 }
 // Share only the two moving surfaces between sections. Labels and controls
 // stay in their native layout, including horizontally scrolled folders.
 const reducedTabs=matchMedia('(prefers-reduced-motion: reduce)')
 const inbox=$('.inbox')
 let moving=[],skin,tail
 function settleSection(){
   for(const a of moving)a.cancel()
   moving=[]
   skin?.remove();tail?.remove()
   skin=tail=null
 }
 function readRail(section){
   const rail=$(section==='chats'?'.folderScroll':section==='calls'?'.callFilter':'.contactFilter',section==='chats'?inbox:pane)
   if(!rail||rail.closest('.hubScroll')?.scrollTop>4)return
   // On a quick reversal start at the currently painted edges.
   const surface=skin||rail,box=surface.getBoundingClientRect()
   if(!box.width)return
   const selection=skin?skin.firstElementChild:$('[aria-pressed=true]',rail)
   const pill=selection?.getBoundingClientRect()
   const side=tail||$('.folderNew,.orderLabel',rail.parentElement)
   const all=$('.tabItems button:first-child > span',rail)
   const label=all?.getBoundingClientRect()
   return {rail,box,side,button:side?.getBoundingClientRect(),alpha:side?+getComputedStyle(side).opacity:0,
     all,label:label?.left>=box.left&&label.right<=box.right?label:null,
     pill:pill?.width&&pill.left>=box.left-1&&pill.right<=box.right+1?pill:null}
 }
 function glideSection(before,direction){
   const dest=view==='chats'?inbox:pane
   if(!dest.clientWidth||displayed==='external')return
   function play(el,frames,duration,extra){
     const a=motion(el,frames,duration,extra)
     if(a)moving.push(a)
     return a
   }
   const after=readRail(view)
   const fade=(el,dx,ms,opacity=.18)=>play(el,[
     {opacity,transform:'translateX('+direction*dx+'px)'},{opacity:1,transform:'none'}
   ],ms)
   // Search, back, divider and dock stay stationary. Only changed content enters.
   fade($('h1',dest),7,215)
   fade($('.listAction svg,.newChat svg',dest),4,210)
   fade($('.editRooms',dest),3,225)
   fade($('.invShelf',dest),10,250)
   const rows=fade($('.rows,.callRows,.contactRows',dest),14,290,.38)
   const tidy=a=>{if(moving.includes(a))settleSection()}
   if(!before||!after||Math.abs(after.box.top-before.box.top)>5||Math.abs(after.box.left-before.box.left)>1){
     if(after)fade($('.tabItems',after.rail),7,240)
     if(rows)rows.onfinish=()=>tidy(rows)
     return
   }
   const {rail,box,pill,side,all,label}=after
   const parent=rail.parentElement.getBoundingClientRect()
   const place=(el,rect)=>{
     el.style.cssText='left:'+(rect.left-parent.left)+'px;top:'+(rect.top-parent.top)+'px;width:'+rect.width+'px;height:'+rect.height+'px'
     el.setAttribute('aria-hidden','true')
     rail.before(el)
   }
   // The auxiliary circle folds into the widening edge, and separates on return.
   if(before.button?.width&&before.alpha&&!side){
     tail=document.createElement('span')
     tail.className='railTail glass'
     tail.innerHTML=$(':scope > svg,:scope > span > svg',before.side)?.outerHTML||''
     place(tail,before.button)
     play(tail,[{opacity:before.alpha,transform:'none'},{opacity:0,transform:'scale(.56)'}],115,{fill:'forwards'})
   }else if(side&&before.alpha<1){
     play(side,[{opacity:before.alpha,transform:'scale('+(before.alpha*.35+.65)+')'},{opacity:1,transform:'none'}],230,{delay:50,fill:'backwards'})
   }else if(side)fade($(':scope > svg,:scope > span > svg',side),4,190)
   skin=document.createElement('div')
   skin.className='railSkin glass'
   place(skin,box)
   const timing={easing:'cubic-bezier(.22,.76,.23,1)',fill:'both'}
   const width=rect=>({width:rect.width+'px'})
   const travel=play(skin,[width(before.box),width(box)],325,timing)
   if(before.pill||pill){
     const thumb=document.createElement('i')
     skin.append(thumb)
     const edge=r=>({...width(r||pill||before.pill),left:((r||pill||before.pill).left-box.left)+'px',opacity:r?1:0})
     play(thumb,[edge(before.pill),edge(pill)],325,timing)
   }
   // «Все» is shared by all three sections. Match the text itself, since
   // the badges and the surrounding buttons have different intrinsic widths.
   if(before.label&&label){
     const dx=before.label.left-label.left
     play(all,[{transform:'translateX('+dx+'px)'},{transform:'none'}],325,timing)
     play($('b',all.parentElement),[{opacity:0,transform:'translateX('+dx+'px)'},{opacity:1,transform:'none'}],325,timing)
   }else fade(all,6,245)
   if(travel)travel.onfinish=()=>tidy(travel)
   else settleSection()
 }
 // An immediate gesture always belongs to the real controls, never the motion layer.
 const interrupt=e=>{
   if(moving.length&&(inbox.contains(e.target)||pane.contains(e.target)))settleSection()
 }
 for(const type of ['pointerdown','keydown','scroll'])layout.addEventListener(type,interrupt,{capture:true,passive:true,signal})
 reducedTabs.addEventListener('change',settleSection,{signal})
 function showTab(next,animate=true){
   const i=tabs.findIndex(([key])=>key===next)
   if(i<0)return
   const prev=tabs.findIndex(([key])=>key===view),before=view
   const glide=animate&&before!==next&&!reducedTabs.matches
   const from=glide&&readRail(before)
   if(before!==next||!animate)settleSection()
   if(before!==next){
     if(before==='calls')filterThumb.reset()
     if(before==='contacts')contactThumb.reset()
     if(before!=='chats')scroll[before]=$('.hubScroll')?.scrollTop||0
     search='';last='';displayed=''
   }
   const start=animate&&before!==next?dock.getBoundingClientRect():null
   view=next
   layout.dataset.view=view
   // The app owns the layout of an externally mounted call journal.
   const builtIn=view==='contacts'||view==='calls'&&!host.mountCalls&&!host.openCallProfile
   layout.classList.toggle('withList',builtIn)
   detail.innerHTML=builtIn?teamPlaceholder(icon,view):''
   pane.hidden=view==='chats'
   if(pane.hidden){external?.setVisible?.(false)}
   thumb.select(i,animate,start)
   $$('.hubTab',nav).forEach(el=>el.setAttribute('aria-current',el.dataset.tab===view?'page':'false'))
   render()
   if(glide)glideSection(from,prev<i?1:-1)
 }
 function update(unread){
   mark('chats',unread)
   render()
 }
 function sortContacts(a,b){
   if(order==='online'&&!!a.online!==!!b.online)return a.online?-1:1
   if(order==='role'){
     const diff=role(a).localeCompare(role(b),'ru')
     if(diff)return diff
   }
   return a.name.localeCompare(b.name,'ru')
 }
 // Keep the live counts and selection separate from the sorted rows.
 const contactFilter=document.createElement('div')
 contactFilter.className='contactFilter glass'
 contactFilter.setAttribute('role','group')
 contactFilter.setAttribute('aria-label','Показать контакты')
 contactFilter.innerHTML='<i class="tabLens filterLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
   ['Все','В сети'].map((text,i)=>'<button type="button" data-directory="'+i+'"><span>'+text+'</span><b></b></button>').join('')+'</div>'
 const contactThumb=wireTabLens({nav:contactFilter,signal,haptic,initial:0,scrollable:true})
 const filters=$$('button',contactFilter)
 let onlineOnly=false
 filters.forEach((button,i)=>{
   button.onclick=()=>{
     if(view!=='contacts'||onlineOnly===!!i)return
     onlineOnly=!!i
     contactThumb.select(i,true)
     render()
     $('.hubScroll').scrollTop=0
     haptic()
   }
 })
 function mountDirectory(list){
   list.innerHTML=`<div class="contactTop">
     <div class="contactTools">
       <label class="orderLabel glass">
         <svg viewBox="0 0 24 24" width="21" height="21" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M7 20V4m-4 4 4-4 4 4m6-4v16m-4-4 4 4 4-4"/></svg>
         <select class="contactOrder" aria-label="Сортировка контактов">
           <option value="name">По имени</option>
           <option value="online">Сначала в сети</option>
           <option value="role">По роли</option>
         </select>
       </label>
     </div></div>
     <div class="contactRows"></div>`
   $('.contactTools',list).prepend(contactFilter)
   const control=$('.contactOrder',list)
   control.value=order
   const caption=()=>{
     control.parentNode.title='Сортировка · '+control.selectedOptions[0].textContent
     control.parentNode.classList.toggle('sorted',order!=='name')
   }
   caption()
   control.onchange=()=>{
     order=control.value
     caption()
     render()
     list.scrollTop=0
     motion($('.contactRows',list),[{opacity:.62},{opacity:1}],160)
   }
 }
 function render(){
   const data=getData();if(!data||signal.aborted)return
   updateAccountButton(account,data.users.find(u=>u.id===data.me),ava)
   const users=data.users.filter(u=>u.id!==data.me)
   const index=new Map(users.map(u=>[u.id,u]))
   const all=host.getCalls?.()||[]
   mark('calls',host.getMissedCount?.()??all.filter(c=>c.result==='missed'&&c.unread&&index.has(c.user)).length)
   if(view==='chats')return
   const log=view==='calls'?all.filter(c=>index.has(c.user)&&Number.isFinite(c.ts)).sort((a,b)=>b.ts-a.ts):[]
   const missedCount=log.filter(c=>c.result==='missed').length

   
   if(view==='calls'&&host.mountCalls){
     if(!latest){latest=document.createElement('div');latest.className='callMount';pane.append(latest);external=host.mountCalls(latest,{showContact:profile,onCall:dial,signal,leaveSection:host.leaveSection})}
     latest.hidden=false;external?.setVisible?.(true)
     for(const el of Array.from(pane.children))if(el!==latest)el.remove()
     displayed='external';return
   }
   if(latest){latest.hidden=true;external?.setVisible?.(false)}
   const isCalls=view==='calls',key=view
   const byName=u=>staffMatch(u,search,match)||match(role(u),search)
   const phoneRow=(c,u)=>{
     const video=c.kind==='video',out=c.direction==='out',bad=c.result==='missed'||c.result==='declined'
     const caption=({missed:'Пропущенный',cancelled:'Отменён',declined:'Отклонён'})[c.result]||(out?'Исходящий':'Входящий')
     const meta=caption+(c.result==='answered'&&c.duration>0?' · '+duration(c.duration):'')
     const kind=video?'video':'audio',target=enabled(c.user,kind)?btn('dial:'+u.id+':'+kind, (video?'Видеозвонок':'Позвонить')+' · '+u.name,icon(video?'CallCamera':'CallHandset',20),'ic hubQuick'):''
     const copy=`${ava(u,52)}<span class="col">
       <span class="row"><strong class="ell">${esc(u.name)}</strong><time>${now(c.ts)}</time></span>
       <small>${icon(video?'CallCamera':out?'ArrowOut':'ArrowIn',15)}<span class="ell">${esc(meta)}</span></small>
     </span>`
     return `<div class="hubLine ${bad?'lost':''}">${btn('contact:'+u.id,u.name+' · '+meta,copy,'hubPerson','data-call="'+c.ts+'"')}${target}</div>`
   }
   if(displayed!==key){
     for(const el of Array.from(pane.children))if(el!==latest)el.remove()
     displayed=key;last=''
     const hdr=
       (exitButton||'<span></span>')+'<h1>'+(isCalls?'Звонки':'Контакты')+'</h1>'+ib(isCalls?'directory':'newDirect',isCalls?'Выбрать контакт':'Новый чат',isCalls?'AddCall':'SquarePen','listAction',21)
     pane.insertAdjacentHTML('beforeend',`<div class="hubHead">${hdr}</div>${'<label class="find hubFind">'+icon('Search',18)+'<input type="search" aria-label="'+(isCalls?'Поиск звонков':'Поиск контактов')+'" placeholder="Поиск" maxlength="160" autocomplete="off" enterkeyhint="search" spellcheck="false"></label>'}<div class="scroll hubScroll"></div>`)
     if(isCalls)$('.hubScroll').append(micRow,callTop,callRows)
     else mountDirectory($('.hubScroll'))
     const input=$('.hubFind input')
     if(input){input.value=search;input.oninput=()=>{search=input.value;render();$('.hubScroll').scrollTop=0}}
   }
   let html='',date=''
   if(isCalls){
     callTop.hidden=callFilter.hidden=!log.length
     micRow.hidden=!!search||!host.micNotice?.()
     segments[0].setAttribute('aria-pressed',String(!missed))
     segments[1].setAttribute('aria-pressed',String(missed))
     badge.hidden=!missedCount
     const count=missedCount>999?'999+':String(missedCount)
     if(badge.textContent!==count){
       badge.textContent=count
       segments[1].setAttribute('aria-label',missedCount?'Пропущенные, '+missedCount:'Пропущенные')
     }
     for(const c of log){
       const u=index.get(c.user)
       if((!byName(u)||missed&&c.result!=='missed'))continue
       const group=day(c.ts)
       if(date!==group)html+='<h3 class="hubGroup">'+esc(date=group)+'</h3>'
       html+=phoneRow(c,u)
     }
     if(!log.length&&host.callsReady?.()===false)html+=grayRows(46)
     else if(!date)html+=empty(search?'Ничего не найдено':missed?'Нет пропущенных звонков':'Пока нет звонков','Phone')+(!search&&!missed?btn('directory','Открыть контакты','Открыть контакты','directoryLink glass'):'')
   }else{
     $('.contactTop').hidden=!!search
     filters.forEach((button,i)=>{
       button.setAttribute('aria-pressed',String(onlineOnly===!!i))
       const count=users.filter(u=>!u.aside&&(!i||u.online)).length
       const badge=$('b',button)
       if(badge.textContent!==String(count))badge.textContent=String(count)
     })
     // Searching always spans the whole directory, even with the online filter selected.
     const people=users.filter(u=>!u.aside&&byName(u)&&(search||!onlineOnly||u.online)).sort(sortContacts)
     let letter=''
     for(const u of people){
       // Retain alphabetical landmarks in longer directories.
       if(order==='name'&&!search&&people.length>12){
         const key=Array.from(u.name.trim())[0]?.toLocaleUpperCase()||'#'
         if(key!==letter)html+='<h3 class="hubGroup">'+esc(letter=key)+'</h3>'
       }
       const label=[u.name,role(u),u.online?'в сети':''].filter(Boolean).join(' · ')
       const lead=ava(u,50).replace('ava ',u.online?'ava online ':'ava ')
       const copy=lead+'<span class="col"><strong class="ell">'+esc(u.name)+'</strong><small class="ell">'+esc([role(u),u.district].filter(Boolean).join(' · '))+'</small></span>'
       html+='<div class="hubLine">'+btn('contact:'+u.id,label,copy,'hubPerson')+'</div>'
     }
     if(!people.length)html=empty(search?'Ничего не найдено':onlineOnly?'Сейчас никого нет в сети':'Нет доступных контактов','UsersRound')
   }
   if(html!==last){
     const list=$('.hubScroll'),y=last?list.scrollTop:(scroll[view])
     const rows=isCalls?callRows:$('.contactRows',list)
     const focus=focusedNode(),action=rows.contains(focus)&&focus.dataset.action
     rows.innerHTML=last=html;list.scrollTop=y
     if(action)$$('[data-action]',rows).find(el=>el.dataset.action===action)?.focus({preventScroll:true})
   }
   if(selected)markContact()
 }
 function reset(){
   settleSection()
   selected=null;order='name'
   thumb.reset()
   filterThumb.select(0,false)
   onlineOnly=false;contactThumb.select(0,false)
   callRows.replaceChildren()
   scroll={contacts:0,calls:0};search='';last='';missed=false;displayed=''
   if(latest){external?.destroy?.();latest.remove();latest=external=null}
 }
 function change(tab){
   playIcon(tab)
   if(tab===view&&!$('.layout.inside')){$(view==='chats'?'.rows':'.hubScroll')?.scrollTo({top:0,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});return}
   closeOverlay()
   if($('.layout.inside'))showRoom(null)
   haptic();showTab(tab)
 }
 function filter(k){
   const next=k==='missed'
   if(next===missed||view!=='calls')return
   missed=next
   filterThumb.select(Number(missed),true)
   render()
   motion(callRows,[{opacity:.69},{opacity:1}],215)
 }
 signal.addEventListener('abort',reset,{once:true})
 return {showTab,change,filter,update,enabled,reset,render,selectContact,resize,page:()=>view}
}


// One capture session per composer. Voice and round video share gestures and cleanup.
function wireRecorder({button,host,onReady,onError,haptic=()=>{},icon,onMode=()=>{}}){
  const holdDelay=280, minClip=360, base=button.innerHTML, label=button.getAttribute('aria-label')
  const circle='<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="4.8" stroke="none" fill="currentColor"/></svg>'
  const events=new AbortController(), options={signal:events.signal}
  const $=s=>host.querySelector(s)
  const time=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
  const bin='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="recLid" d="M3.3 6.4h17.4 M8.7 6.4V5A1.7 1.7 0 0 1 10.4 3.3h3.2A1.7 1.7 0 0 1 15.3 5v1.4"/><path d="M5.5 9 6.3 19q.2 2 2.4 2h6.6q2.2 0 2.4-2l.8-10M10 10.5l.2 6.5M14 10.5l-.2 6.5"/></svg>'
  let current=null, pointer=null, ignoreClick=false, destroyed=false, round=false
  host.classList.add('recHost')
  host.hidden=true
  button.classList.add('recKey')
  buttonMode('idle')
  function buttonMode(mode){
    const meta={exporting:['X','Отменить обработку'],requesting:['X','Отменить запрос'],recording:['Square','Остановить запись'],preview:['ArrowUp',current?.video?'Отправить видеосообщение':'Отправить голосовое']}
    if(meta[mode]){
      button.removeAttribute('aria-description')
      button.dataset.rec=mode
      button.setAttribute('aria-label',meta[mode][1])
      button.innerHTML=mode==='recording'?'<span class="stopShape"></span>'+(current.video?circle:base):icon(meta[mode][0],24)
    }else{
      delete button.dataset.rec
      button.dataset.mode=round?'round':'voice'
      button.innerHTML=round?circle:base
      button.setAttribute('aria-label',round?'Записать видеосообщение':label||'Записать голосовое')
      button.setAttribute('aria-description','Удерживайте для записи. Нажмите, чтобы перейти к '+(round?'голосовым сообщениям.':'видеосообщениям.'))
    }
  }
  function toggleMode(){
    if(current||destroyed||button.disabled||button.hidden)return
    round=!round
    buttonMode('idle')
    button.firstElementChild?.classList.add('recSwitch')
    haptic()
  }
  function mode(t,value){
    t.mode=value
    buttonMode(value)
    host.hidden=false
    onMode(value,t.video)
    haptic()
  }
  function release(t){
    t.closeEditor?.()
    t.closeEditor=null
    clearInterval(t.tick)
    t.observer?.disconnect()
    clearTimeout(t.limit)
    clearInterval(t.paintTimer)
    if(t.live){
      if(t.frameToken!=null)t.live.cancelVideoFrameCallback?.(t.frameToken)
      t.live.onresize=null
      t.live.pause()
      t.live.srcObject=null
      t.live=null
    }
    t.cropped?.getTracks().forEach(track=>track.stop())
    t.cropped=null
    t.stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})
    t.stream=null
    const ctx=t.ctx
    if(ctx&&ctx.state!=='closed')ctx.close().catch(()=>{})
    t.ctx=null
    if(t.media){
      t.media.onerror=t.media.onended=t.media.ontimeupdate=null
      t.media.pause()
      t.media.removeAttribute('src')
      t.media.load()
      t.media=null
    }
  }
  function reset(){
    clearPointer()
    const t=current
    if(!t)return
    current=null
    t.busy?.abort()
    clearTimeout(t.discard)
    clearTimeout(t.binClick)
    if(t.rec){
      t.rec.ondataavailable=t.rec.onstop=t.rec.onerror=null
      if(t.rec.state!=='inactive')try{t.rec.stop()}catch{}
    }
    release(t)
    host.replaceChildren()
    host.hidden=true
    host.inert=false
    host.classList.remove('recClear','recHold','recSwipe','recLocked','recPress','recVideo','recPaused','recEditor')
    for(const key of ['--lift','--pull'])host.style.removeProperty(key)
    button.style.removeProperty('--level')
    button.style.removeProperty('--rise')
    button.style.removeProperty('--pull-key')
    buttonMode('idle')
    if(!destroyed)onMode('idle',t.video)
  }
  function fail(t,message){
    if(current!==t)return
    if(t.takes.length){
      if(t.rec)t.rec.onstop=t.rec.onerror=t.rec.ondataavailable=null
      release(t)
      t.parts=[]
      t.rec=null
      t.left=0
      t.right=t.seconds=lengthOf(t.takes)
      editor(t)
    }else reset()
    if(message)onError(message)
  }
  function discard(t){
    if(!t||current!==t||t.discard)return
    clearPointer()
    if(t.mode==='requesting'){reset();return}
    if(t.rec)t.rec.onstop=t.rec.onerror=t.rec.ondataavailable=null
    if(t.rec&&t.rec.state!=='inactive')try{t.rec.stop()}catch{}
    release(t)
    const target=$('.recTrash'),wave=$('.recWave')
    if(!target?.animate||!wave?.childElementCount||document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches){
      reset();haptic();return
    }
    const keyboard=target.matches(':focus-visible')
    // Keep the row in place until the lid closes, without keeping any live media.
    t.discard=setTimeout(()=>{
      if(current!==t)return
      reset()
      if(keyboard&&button.isConnected&&!document.hidden)button.focus({preventScroll:true})
    },528)
    t.binClick=setTimeout(()=>{if(current===t&&!document.hidden)haptic()},428)
    t.mode='discarding'
    onMode(t.mode,t.video)
    host.inert=true
    host.classList.remove('recPaused','recLocked','recHold','recPress')
    host.classList.add('recClear')
    try{foldWave(target,wave)}catch{reset()}
  }

  // Same hinge, impact and curved waveform motion as the Support recorder.
  function foldWave(target,wave){
    const fly=(node,frames,duration,delay,easing,fill)=>node.animate(frames,{duration,delay,easing,fill})
    const bin=target.querySelector('svg'),lid=target.querySelector('.recLid')
    const strips=Array.from(wave.children)
    const b=target.getBoundingClientRect(),w=wave.getBoundingClientRect()
    const cx=b.left+b.width/2+3,cy=b.top+b.height/2
    const widths=strips.map(el=>el.getBoundingClientRect())
    // The hinge is on the left. The open mouth faces the arriving wave.
    fly(lid,[
      {transform:'rotate(0deg)'},{transform:'rotate(6deg)',offset:.09},
      {transform:'rotate(-91deg)',offset:.29},{transform:'rotate(-79deg)',offset:.42},
      {transform:'rotate(-84deg)',offset:.73},{transform:'rotate(0deg)',offset:.84},
      {transform:'rotate(-13deg)',offset:.90},{transform:'rotate(0deg)'}
    ],510,0,'linear','forwards')
    fly(bin,[
      {transform:'none'},{transform:'translate(0,2px) scale(1.03,.84)',offset:.10},
      {transform:'translate(3px,-1px) scale(1.25) rotate(-5deg)',offset:.32},
      {transform:'translate(3px,0) scale(1.17) rotate(2deg)',offset:.66},
      {transform:'translate(3px,1px) scale(1.2,1.09)',offset:.78},
      {transform:'translate(3px,3px) scale(1.23,.94)',offset:.835},
      {transform:'translateY(-1px) scale(1.04,1.09)',offset:.92},
      {transform:'translateY(1px) scale(.86)',opacity:1,offset:.96},
      {transform:'scale(.5)',opacity:0}
    ],528,0,'linear','forwards')
    // Match the original heights. Animate at most 16 groups along a common curved path.
    const stride=Math.ceil(strips.length/16)
    const pool=document.createDocumentFragment()
    const flights=[]
    for(let i=0;i<strips.length;i+=stride){
      const start=widths[i],last=widths[Math.min(strips.length,i+stride)-1]
      const group=document.createElement('span')
      const x=(start.left+last.right)/2
      group.className='recFold'
      group.style.left=(start.left-w.left)+'px'
      group.style.width=(last.right-start.left)+'px'
      for(let j=i;j<Math.min(strips.length,i+stride);j++){
        const bar=strips[j]
        bar.style.width=widths[j].width+'px'
        bar.style.height=widths[j].height+'px'
        group.append(bar)
      }
      pool.append(group)
      const dx=cx-x,dy=cy-(w.top+w.height/2),part=i/strips.length
      const arc=19+Math.min(10,-dx*.048)
      // Quadratic approach. All motion is on transform and opacity.
      const keys=[{transform:'none',opacity:1,offset:0}]
      for(let j=1;j<=12;j++){
        const u=j/12,a=u*u*(2.7-1.7*u),q=1-u
        const px=dx*a,py=dy*a-4*arc*q*u-1.5*u
        const k=1-.89*a
        keys.push({offset:u,opacity:u<.86?1:Math.max(0,(1-u)/.14),
           transform:'translate3d('+px.toFixed(2)+'px,'+py.toFixed(2)+'px,0) rotate('+Math.round(40*Math.sin(u*Math.PI))+'deg) scale('+k.toFixed(3)+')'})
      }
      flights.push([group,keys,264+part*34,12+part*102])
    }
    wave.replaceChildren(pool)
    for(const f of flights)fly(...f,'linear','both')
  }

  function roundPreview(t,preview){
    // The camera is muted locally; only review playback may use the speakers.
    const frame=document.createElement('div')
    frame.className='recRound'
    frame.innerHTML='<video playsinline disablepictureinpicture disableremoteplayback></video>'+
      '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="49" pathLength="100" transform="rotate(-90 50 50)"/></svg>'
    const video=frame.querySelector('video')
    t.progress=frame.querySelector('circle')
    host.append(frame)
    if(preview){
      video.setAttribute('aria-label','Просмотр видеосообщения')
      video.onclick=()=>$('.recPlay')?.click()
      return video
    }
    t.live=video
    video.setAttribute('aria-label','Камера')
    const camera=t.stream.getVideoTracks()[0]
    const facing=camera.getSettings?.().facingMode||cameraFacing(camera.label)
    if(facing!=='environment')video.classList.add('selfie')
    video.muted=true
    video.srcObject=t.stream
    return video
  }
  function cameraFacing(label){
    if(/environment|\b(back|rear|world)\b|задн|основн|тылов/i.test(label))return 'environment'
    if(/\b(front|user|selfie)\b|передн|фронтальн/i.test(label))return 'user'
  }
  function cameraSwitch(t,live,cameras){
    const frame=live.parentElement,first=t.stream.getVideoTracks()[0]
    const settings=first.getSettings?.()||{}
    let index=cameras.findIndex(d=>d.deviceId===settings.deviceId)
    if(index<0)index=cameras.findIndex(d=>d.label&&d.label===first.label)
    if(index<0)index=Math.max(0,cameras.findIndex(d=>cameraFacing(d.label)===settings.facingMode))
    const flip=document.createElement('button')
    flip.type='button'
    flip.className='recFlip cursor-interaction'
    flip.setAttribute('aria-label','Переключить камеру')
    flip.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 11a10 7 0 0 1 17.7-3.5L21.5 10m0-5v5h-5M22 13a10 7 0 0 1-17.7 3.5L2.5 14m0 5v-5h5"/></svg>'
    frame.append(flip)
    // Only change the preview's camera. MediaRecorder keeps its original canvas
    // and microphone tracks through every swap, including on single-open phones.
    const active=()=>t.live===live&&current===t&&t.mode==='recording'&&!t.stopping
    const ended=first.onended
    async function replace(i,selfie){
      const stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{
        deviceId:{exact:cameras[i].deviceId},width:{ideal:480},height:{ideal:480},
        aspectRatio:{ideal:1},frameRate:{ideal:24,max:30}
      }})
      const track=stream.getVideoTracks()[0]
      for(const item of stream.getTracks())if(!active()||item!==track)item.stop()
      if(!active())return
      if(!track||track.readyState==='ended')throw Error('Camera unavailable')
      const old=t.stream.getVideoTracks()[0]
      old.onended=null
      old.stop()
      t.stream.removeTrack(old)
      t.stream.addTrack(track)
      track.onended=ended
      track.enabled=!t.pausedAt
      const facing=track.getSettings?.().facingMode||cameraFacing(cameras[i].label)
      live.classList.toggle('selfie',facing?facing!=='environment':selfie)
      live.srcObject=t.stream
      if(!t.pausedAt)try{await live.play()}catch(error){if(active()&&!t.pausedAt)throw error}
      index=i
    }
    async function change(){
      if(!active()||t.pausedAt||flip.disabled)return
      const original=t.stream.getVideoTracks()[0],selfie=live.classList.contains('selfie')
      const opposite=cameras.findIndex((d,i)=>i!==index&&cameraFacing(d.label)===(selfie?'environment':'user'))
      const next=opposite<0?(index+1)%cameras.length:opposite
      flip.disabled=true
      original.onended=null
      haptic()
      try{
        try{await replace(next,!selfie)}
        catch(error){
          if(!active()||!['NotReadableError','AbortError'].includes(error.name))throw error
          // Some devices refuse a second camera until the first lens is released.
          original.stop()
          await replace(next,!selfie)
        }
      }catch{
        if(!active())return
        if(original.readyState==='live'&&!original.muted)original.onended=ended
        else try{await replace(index,selfie)}catch{if(active())stop(t)}
        if(current===t&&!t.discard)onError('Не удалось переключить камеру.')
      }finally{flip.disabled=false}
    }
    flip.onclick=change
    frame.ondblclick=e=>{if(e.target===frame)change()}
  }
  async function squareStream(t){
    const live=roundPreview(t,false)
    await live.play()
    if(current!==t)return
    let cameras=[]
    try{
      const devices=await navigator.mediaDevices.enumerateDevices()
      cameras=[...new Map(devices.filter(d=>d.kind==='videoinput'&&d.deviceId&&d.deviceId!=='default').map(d=>[d.deviceId,d])).values()]
    }catch{} // Device names may be restricted even after a user grants access.
    if(current!==t)return
    const canvas=document.createElement('canvas')
    const switchable=cameras.length>1&&!!canvas.captureStream
    const square=()=>live.videoWidth>0&&live.videoWidth===live.videoHeight&&live.videoWidth<=480
    const unsupported=()=>fail(t,'Не удалось получить квадратное видео с этой камеры.')
    if(!switchable&&square()){
      // Abort if a camera changes resolution outside the original crop.
      live.onresize=()=>{if(!square())unsupported()}
      return t.stream
    }
    const side=Math.min(480,live.videoWidth,live.videoHeight)
    if(!side||!canvas.captureStream)return unsupported()
    canvas.width=canvas.height=side-(side%2)
    const ctx=canvas.getContext('2d',{alpha:false})
    if(!ctx)return unsupported()
    // Match object-fit:cover in the preview and never encode the hidden margins.
    function draw(){
      if(live.readyState<2)return
      const w=live.videoWidth,h=live.videoHeight,s=Math.min(w,h)
      if(s)ctx.drawImage(live,(w-s)/2,(h-s)/2,s,s,0,0,canvas.width,canvas.height)
    }
    draw()
    const cropped=t.cropped=canvas.captureStream(24)
    if(!cropped.getVideoTracks().length)return unsupported()
    if(switchable)cameraSwitch(t,live,cameras)
    if(!switchable&&live.requestVideoFrameCallback){
      const render=()=>{
        if(t.live!==live)return
        draw()
        t.frameToken=live.requestVideoFrameCallback(render)
      }
      t.frameToken=live.requestVideoFrameCallback(render)
    }else t.paintTimer=setInterval(draw,1000/24)
    return new MediaStream([...cropped.getVideoTracks(),...t.stream.getAudioTracks()])
  }
  function progress(t,fraction){
    if(t.progress)t.progress.style.strokeDashoffset=String(100*(1-Math.min(1,Math.max(0,fraction))))
  }
  function strip(t){
    const wave='<div class="recWave" aria-hidden="true"></div>'
    const timer='<time>0:00</time>'
    const hint='<span class="recSwipeHint" aria-hidden="true">'+icon('ChevronLeft',16)+'<span>Влево для отмены</span></span>'
    const pause='<button type="button" class="recPause cursor-interaction" aria-label="Приостановить запись">'+icon('Pause',20)+'</button>'
    const review='<button type="button" class="recReview cursor-interaction" aria-label="Остановить и проверить запись">'+icon('Play',17)+'</button>'
    const lock='<span class="recLock" aria-hidden="true"><svg width="24" height="26" viewBox="-2 -3 24 26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path class="shackle" d="M6 9V6a4 4 0 0 1 8 0v3"/><rect x="3.5" y="9" width="13" height="10" rx="3"/><path d="M10 13v2"/></svg>'+icon('ChevronUp',15)+'</span>'
    const controls='<button type="button" class="recTrash cursor-interaction" aria-label="Удалить запись">'+bin+'<span>Отмена</span></button>'+
      '<div class="recStrip"><i class="recDot"></i>'+review+timer+wave+hint+pause+'</div>'+lock
    if(t.live){
      $('.recWait').remove()
      host.insertAdjacentHTML('beforeend',controls)
    }else host.innerHTML=controls
    $('.recTrash').onclick=()=>discard(t)
    t.clock=$('time')
    t.clock.textContent=time(t.prefix)+',00'
    $('.recPause').onclick=()=>pauseCapture(t)
    $('.recReview').onclick=()=>{t.listen=true;stop(t)}
    const rail=$('.recWave')
    function resize(){
      if(current!==t||t.discard)return
      const n=Math.max(8,Math.min(96,Math.round(rail.clientWidth/4.5)))
      if(t.bars?.length===n&&rail.firstChild)return
      rail.innerHTML='<i></i>'.repeat(n)
      t.bars=Array.from(rail.children)
    }
    resize()
    if(window.ResizeObserver){
      t.observer=new ResizeObserver(resize)
      t.observer.observe(rail)
    }
  }
  // A take keeps its original file. All editor coordinates are seconds on
  // the joined timeline. Never append encoded WebM/MP4 bytes to one another.
  const lengthOf=parts=>parts.reduce((sum,p)=>sum+p.end-p.start,0)
  function selection(t){
    const selected=[]
    let offset=0
    for(const part of t.takes){
      const start=part.start+Math.max(0,t.left-offset)
      const end=Math.min(part.end,part.start+t.right-offset)
      if(end>start+1e-6)selected.push({...part,start,end})
      offset+=part.end-part.start
    }
    return selected
  }
  async function send(t){
    if(t!==current||t.discard||t.busy)return
    const parts=selection(t),seconds=lengthOf(parts)
    if(seconds<.349){onError('Запись слишком короткая.');return}
    let file=parts[0].file
    if(parts.length>1||parts[0].start>1e-6||parts[0].end<parts[0].duration-1e-6){
      release(t)
      const controller=t.busy=new AbortController()
      host.classList.remove('recEditor','recLocked','recPaused')
      host.innerHTML='<div class="recWait" role="status">Подготовка<progress max="1" value="0" aria-label="Обработка записи"></progress></div>'
      const bar=$('progress')
      const cancel=()=>{
        if(t!==current||!t.busy)return
        t.cancelExport=t.busy=null
        controller.abort()
        editor(t)
      }
      t.cancelExport=cancel
      mode(t,'exporting')
      try{
        file=await exportRecording(parts,{video:t.video,signal:controller.signal,onProgress:f=>{bar.value=f}})
        if(!file?.size||file.size>10*1024*1024)throw Error('size')
      }catch(error){
        if(t!==current||controller.signal.aborted)return
        cancel()
        onError('Не удалось подготовить запись. Оригинал сохранён в редакторе.')
        return
      }
      if(t!==current||controller.signal.aborted)return
    }
    reset()
    haptic()
    const duration=Number(seconds.toFixed(2))
    if(t.video)onReady(file,duration,true)
    else onReady(file,duration)
  }
  function preview(t){
    if(t!==current||t.discard)return
    release(t)
    const duration=t.seconds||Math.min(t.max,(performance.now()-t.start)/1000)
    if(!t.parts.length||duration<.35){fail(t,'Запись слишком короткая. Попробуйте ещё раз.');return}
    const mime=(t.rec.mimeType||t.parts[0].type).split(';')[0]
    const formats=t.video?{'video/webm':'webm','video/mp4':'mp4'}:{'audio/webm':'webm','audio/mp4':'m4a','audio/ogg':'ogg'}
    const ext=formats[mime]
    if(!ext){fail(t,'Этот формат записи не поддерживается.');return}
    const file=new File(t.parts,(t.video?'round.':'voice.')+ext,{type:mime})
    if(t.video&&file.size>10*1024*1024){fail(t,'Видео больше 10 МБ. Запишите более короткий ролик.');return}
    t.parts=[]
    t.rec=null
    t.takes.push({file,duration,start:0,end:duration,peaks:t.peaks})
    t.left=0
    t.seconds=t.right=lengthOf(t.takes)
    if(t.sendOnStop){send(t);return}
    editor(t,t.listen&&!document.hidden)
  }
  function editor(t,listen=false){
    host.classList.remove('recPaused','recLocked','recHold','recPress','recSwipe')
    host.classList.add('recEditor')
    const slider=(id,title)=>'<span class="'+id+'" role="slider" aria-label="'+title+'" tabindex="0"></span>'
    host.innerHTML='<div class="recStrip">'+
      '<button type="button" class="recPlay cursor-interaction"></button>'+
      '<time></time><span class="recTotal"></span>'+
      '<button type="button" class="recTrash cursor-interaction" aria-label="Удалить запись">'+bin+'</button>'+
      '<button type="button" class="recResume cursor-interaction" aria-label="Продолжить запись">'+(t.video?circle:base)+'</button></div>'+
      '<div class="recTrack"><div class="recTimeline"><div class="recWave" aria-hidden="true"></div>'+
      (t.video?'<canvas aria-hidden="true"></canvas>':'')+
      '<span class="recRange"></span>'+slider('recIn','Начало записи')+slider('recOut','Конец записи')+slider('recCursor','Позиция воспроизведения')+'</div></div>'
    mode(t,'preview')
    const rail=$('.recTimeline'),wave=$('.recWave'),play=$('.recPlay'),resume=$('.recResume')
    const clock=$('time'),total=$('.recTotal'),handles=[$('.recIn'),$('.recOut'),$('.recCursor')]
    const media=t.media=t.video?roundPreview(t,true):new Audio()
    const clips=[]
    let offset=0,playing=false,position=t.left,active=null,frame,drag=null,attempt=0
    for(const p of t.takes){
      clips.push({...p,offset,url:URL.createObjectURL(p.file)})
      offset+=p.end-p.start
    }
    const clipAt=s=>clips.find(p=>s<p.offset+(p.end-p.start)-1e-6)||clips[clips.length-1]
    const local=(p,s)=>Math.min(p.end,Math.max(p.start,p.start+s-p.offset))
    const clamp=(n,lo,hi)=>Math.min(hi,Math.max(lo,n))
    const valid=()=>t===current&&t.media===media
    const stamp=s=>time(Math.round(s*10)/10)+','+(Math.round(s*10)%10)
    const minimum=Math.min(minClip/1000,t.seconds)
    const percent=x=>(x/t.seconds*100).toFixed(4)+'%'
    function draw(){
      rail.style.setProperty('--from',percent(t.left))
      rail.style.setProperty('--to',percent(t.right))
      rail.style.setProperty('--pos',percent(position))
      const render=(i,min,max,value)=>{
        const el=handles[i]
        el.setAttribute('aria-valuemin',min.toFixed(3))
        el.setAttribute('aria-valuemax',max.toFixed(3))
        el.setAttribute('aria-valuenow',value.toFixed(3))
        el.setAttribute('aria-valuetext',stamp(value))
      }
      render(0,0,t.right-minimum,t.left)
      render(1,t.left+minimum,t.seconds,t.right)
      render(2,t.left,t.right,position)
      const fraction=(position-t.left)/(t.right-t.left)
      progress(t,fraction)
      clock.textContent=stamp(position-t.left)
      total.textContent=' / '+stamp(t.right-t.left)
      resume.disabled=(t.video?60:120)-(t.right-t.left)<.36
      if(!t.video)t.bars.forEach((bar,i)=>{
        const s=(i+.5)*t.seconds/t.bars.length
        bar.classList.toggle('recPlayed',s>=t.left&&s<position)
        bar.classList.toggle('recExcluded',s<t.left||s>t.right)
      })
    }
    const renderWave=()=>{
      const count=clamp(Math.round(rail.clientWidth/4),12,200)
      if(wave.childElementCount===count)return
      wave.innerHTML='<i></i>'.repeat(count)
      t.bars=Array.from(wave.children)
      t.bars.forEach((bar,i)=>{
        const s=(i+.5)*t.seconds/count,p=clipAt(s),n=p.peaks.length
        const start=Math.floor(local(p,i*t.seconds/count)/p.duration*n)
        const end=Math.max(start+1,Math.floor(local(p,(i+1)*t.seconds/count)/p.duration*n))
        const peak=Math.max(0,...p.peaks.slice(start,end))
        bar.style.height=Math.round(3+23*Math.sqrt(Math.max(0,peak-.1)))+'px'
      })
      draw()
    }
    renderWave()
    if(window.ResizeObserver){
      t.observer=new ResizeObserver(()=>{if(valid())renderWave()})
      t.observer.observe(rail)
    }
    function state(on){
      playing=on
      play.innerHTML=icon(on?'Pause':'Play',19)
      play.setAttribute('aria-label',on?'Пауза':t.video?'Посмотреть запись':'Прослушать запись')
      cancelAnimationFrame(frame)
      if(on)frame=requestAnimationFrame(tick)
      else{attempt++;media.pause()}
    }
    function startPlayback(){
      const id=++attempt
      media.play().catch(()=>{
        if(!valid()||id!==attempt)return
        state(false)
        onError('Нажмите на воспроизведение ещё раз.')
      })
    }
    function seek(s){
      position=clamp(s,t.left,t.right)
      const part=clipAt(position)
      if(part!==active){
        active=part
        attempt++
        media.src=part.url
      }
      media.currentTime=local(part,position)
      if(playing)startPlayback()
      draw()
    }
    function next(){
      const end=active.offset+active.end-active.start
      if(end>=t.right-.001){
        state(false)
        seek(t.left)
      }else seek(end)
    }
    function tick(){
      if(!playing||!valid())return
      if(!media.seeking&&media.readyState>=2){
        const s=active.offset+media.currentTime-active.start
        if(s>=t.right||media.currentTime>=active.end)next()
        else if(Math.abs(s-position)>.012){position=clamp(s,t.left,t.right);draw()}
      }
      if(playing)frame=requestAnimationFrame(tick)
    }
    media.onended=()=>{if(valid()&&playing&&media.ended)next()}
    play.onclick=()=>{
      if(!valid())return
      if(playing){state(false);return}
      if(position>=t.right-.025)seek(t.left)
      state(true)
      startPlayback()
    }
    $('.recTrash').onclick=()=>discard(t)
    resume.onclick=()=>{
      if(!valid()||resume.disabled)return
      const takes=selection(t)
      release(t)
      current=null
      host.classList.remove('recEditor')
      begin(t.video,takes)
    }
    function adjust(i,s){
      if(i===0)t.left=clamp(s,0,t.right-minimum)
      if(i===1)t.right=clamp(s,t.left+minimum,t.seconds)
      seek(i===0?t.left:i===1?t.right:s)
    }
    function finishDrag(){
      if(!drag)return
      if(drag.i===1)seek(t.left)
      if(drag.restart&&position<t.right)play.click()
      drag=null
      rail.classList.remove('scrubbing')
    }
    const track=$('.recTrack')
    const coordinate=x=>{
      const box=rail.getBoundingClientRect()
      return (x-box.left)/box.width*t.seconds
    }
    track.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0||drag||!valid())return
      e.preventDefault()
      const i=e.target===handles[0]?0:e.target===handles[1]?1:2
      const value=coordinate(e.clientX)
      const delta=e.target===handles[i]?value-[t.left,t.right,position][i]:0
      drag={i,id:e.pointerId,restart:i===2&&playing,delta}
      state(false)
      rail.classList.add('scrubbing')
      track.setPointerCapture(e.pointerId)
      if(i===2)adjust(i,value-drag.delta)
    }
    track.onpointermove=e=>{
      if(drag?.id===e.pointerId)adjust(drag.i,coordinate(e.clientX)-drag.delta)
    }
    track.onpointerup=track.onpointercancel=track.onlostpointercapture=e=>{
      if(drag?.id===e.pointerId)finishDrag()
    }
    handles.forEach((el,i)=>el.onkeydown=e=>{
      const step=e.shiftKey?1:.1
      const s=[t.left,t.right,position][i]
      const keys={ArrowLeft:s-step,ArrowRight:s+step,Home:0,End:t.seconds}
      if(!Object.hasOwn(keys,e.key))return
      e.preventDefault()
      state(false)
      adjust(i,keys[e.key])
    })
    // Read the filmstrip from a separate muted decoder; scrubbing always owns
    // the visible video and the camera is already released.
    const film=$('canvas')
    let sampler
    if(film){
      sampler=document.createElement('video')
      sampler.muted=true
      sampler.playsInline=true
      const count=clamp(Math.round(rail.clientWidth/34),5,24)
      film.width=count*72
      film.height=72
      const ctx=film.getContext('2d')
      let index=0,source
      const sample=()=>{
        if(!valid()||index>=count)return
        const s=(index+.5)*t.seconds/count,p=clipAt(s)
        if(source!==p){
          source=p
          sampler.src=p.url
          sampler.onloadedmetadata=sample
          return
        }
        sampler.currentTime=local(p,s)
      }
      sampler.onseeked=()=>{
        if(!valid()||sampler.readyState<2)return
        ctx.drawImage(sampler,index*72,0,72,72)
        index++
        if(index===count)film.classList.add('ready')
        else sample()
      }
      sample()
    }
    t.closeEditor=()=>{
      state(false)
      if(sampler){
        sampler.onseeked=sampler.onloadedmetadata=null
        sampler.removeAttribute('src')
        sampler.load()
      }
      clips.forEach(c=>URL.revokeObjectURL(c.url))
    }
    state(false)
    seek(position)
    if(listen)play.click()
  }
  // Leave the recorder intact on pause so resume produces one decodable clip.
  function pauseCapture(t){
    if(t!==current||t.stopping||t.discard||t.mode!=='recording')return
    const key=$('.recPause'),resume=!!t.pausedAt
    try{
      if(resume){
        t.start+=performance.now()-t.pausedAt
        t.pausedAt=0
        t.stream.getTracks().forEach(track=>track.enabled=true)
        t.live?.play().catch(()=>{if(t===current&&!t.pausedAt)stop(t)})
        t.rec.resume()
        t.limit=setTimeout(()=>stop(t),Math.max(0,t.max*1000-(performance.now()-t.start)))
      }else{
        t.rec.pause()
        t.pausedAt=performance.now()
        clearTimeout(t.limit)
        t.live?.pause()
        t.stream.getTracks().forEach(track=>track.enabled=false)
      }
    }catch{stop(t);return}
    host.classList.toggle('recPaused',!resume)
    key.innerHTML=resume?icon('Pause',20):t.video?circle:base
    key.setAttribute('aria-label',resume?'Приостановить запись':'Продолжить запись')
    onMode(resume?'recording':'paused',t.video)
    haptic()
  }
  function stop(t,sendOnStop=false){
    if(current!==t||t.mode!=='recording'||t.stopping||t.discard)return
    t.stopping=true
    t.sendOnStop=sendOnStop
    host.classList.remove('recHold','recSwipe','recPress')
    t.seconds=Math.min(t.max,((t.pausedAt||performance.now())-t.start)/1000)
    try{
      if(t.rec.state!=='inactive')t.rec.stop()
      release(t)
    }catch{fail(t,'Не удалось завершить запись.')}
  }
  function meter(t){
    let analyser,bytes
    try{
      t.ctx=new (window.AudioContext||window.webkitAudioContext)()
      analyser=t.ctx.createAnalyser()
      analyser.fftSize=512
      bytes=new Uint8Array(analyser.fftSize)
      t.ctx.createMediaStreamSource(t.stream).connect(analyser)
      t.ctx.resume().catch(()=>{})
    }catch{analyser=null}
    t.tick=setInterval(()=>{
      if(current!==t||t.stopping||t.discard||t.pausedAt)return
      const elapsed=(performance.now()-t.start)/1000
      if(elapsed>=t.max){stop(t);return}
      const shown=t.prefix+elapsed
      progress(t,shown/(t.max+t.prefix))
      t.clock.textContent=time(shown)+','+String(Math.floor(shown*100)%100).padStart(2,'0')
      if(!analyser)return
      let sum=0,rms
      if(analyser.getFloatTimeDomainData){
        const wave=t.wave||(t.wave=new Float32Array(analyser.fftSize))
        analyser.getFloatTimeDomainData(wave)
        for(const sample of wave)sum+=sample*sample
        rms=Math.sqrt(sum/wave.length)
      }else{
        analyser.getByteTimeDomainData(bytes)
        for(const sample of bytes)sum+=(sample-128)**2
        rms=Math.sqrt(sum/bytes.length)/128
      }
      t.top=Math.max(rms,(t.top||0)*.995,.01)
      const loud=Math.max(0,1+Math.log10(Math.max(rms,1e-6)/t.top)*20/30)
      const peak=.1+.75*loud
      t.peaks.push(peak)
      const offset=t.peaks.length-t.bars.length
      t.bars.forEach((bar,i)=>bar.style.height=((t.peaks[i+offset]||.1)*20)+'px')
      if(host.classList.contains('recHold'))button.style.setProperty('--level',Math.min(1,.1+.9*loud).toFixed(2))
    },65)
  }
  async function begin(video,takes=[]){
    if(current||destroyed)return
    const prefix=lengthOf(takes)
    const t=current={takes,prefix,parts:[],peaks:[],video,max:(video?60:120)-prefix}
    if(!navigator.mediaDevices?.getUserMedia||typeof MediaRecorder==='undefined'){
      clearPointer()
      fail(t,video?'Камера недоступна.':'Микрофон недоступен. Прикрепите аудиофайл.')
      return
    }
    host.classList.toggle('recVideo',video)
    host.innerHTML='<span class="recWait" role="status">'+(video?'Камера и микрофон…':'Доступ к микрофону…')+'</span>'
    mode(t,'requesting')
    try{
      const camera={facingMode:{ideal:'user'},width:{ideal:480},height:{ideal:480},aspectRatio:{ideal:1},frameRate:{ideal:24,max:30}}
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,autoGainControl:false},video:video?camera:false})
      if(current!==t){stream.getTracks().forEach(track=>track.stop());return}
      t.stream=stream
      if(video&&(!stream.getVideoTracks().length||!stream.getAudioTracks().length))return fail(t,'Нужен доступ к камере и микрофону.')
      stream.getTracks().forEach(track=>track.onended=()=>{
        if(t.mode==='recording')stop(t)
        else if(t.mode==='requesting')fail(t,'Доступ к устройству прерван.')
      })
      const input=video?await squareStream(t):stream
      if(current!==t||!input)return
      const formats=video?['video/webm;codecs=vp8,opus','video/mp4','video/webm']:['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm']
      const mimeType=formats.find(x=>MediaRecorder.isTypeSupported?.(x))
      const settings=mimeType?{mimeType,audioBitsPerSecond:video?64000:128000}:{}
      if(video)settings.videoBitsPerSecond=900000
      const rec=t.rec=new MediaRecorder(input,settings)
      rec.ondataavailable=e=>{if(e.data.size&&current===t)t.parts.push(e.data)}
      rec.onstop=()=>preview(t)
      rec.onerror=()=>fail(t,video?'Не удалось записать видео. Попробуйте ещё раз.':'Микрофон недоступен. Попробуйте ещё раз.')
      rec.start()
      t.start=performance.now()
      strip(t)
      host.classList.add('recPress','recHold')
      mode(t,'recording')
      if(takes.length)lockRecording()
      else if(pointer)move(pointer.dx,pointer.dy)
      meter(t)
      t.limit=setTimeout(()=>stop(t),t.max*1000)
    }catch(error){
      if(video)fail(t,error.name==='NotAllowedError'?'Разрешите доступ к камере и микрофону в настройках устройства.':'Не удалось начать запись. Проверьте камеру и микрофон.')
      else fail(t,error.name==='NotAllowedError'?'Разрешите доступ к микрофону в настройках устройства.':'Не удалось начать запись. Проверьте микрофон.')
    }
  }
  function clearPointer(){
    if(pointer&&pointer.id!=='key')ignoreClick=true
    clearTimeout(pointer?.delay)
    pointer=null
    button.classList.remove('recArming')
  }
  // Arm on press. Permission, presence, streams and timers only start on hold.
  function arm(id,x,y){
    if(pointer||current||destroyed||button.disabled||button.hidden)return
    const p=pointer={id,x,y,dx:0,dy:0,locked:false}
    button.classList.add('recArming')
    p.delay=setTimeout(()=>{
      if(pointer!==p)return
      button.classList.remove('recArming')
      if(document.hidden||button.disabled||button.hidden||!button.isConnected||button.closest('[inert]'))return clearPointer()
      begin(round)
    },holdDelay)
  }
  function lockRecording(){
      host.classList.remove('recHold','recSwipe','recPress')
      host.classList.add('recLocked')
      button.innerHTML=icon('ArrowUp',24)
      button.setAttribute('aria-label',current.video?'Отправить видеосообщение':'Отправить голосовое')
      $('.recTrash').setAttribute('aria-label','Отменить запись')
      haptic()
  }
  function move(dx,dy){
    if(!pointer||pointer.locked)return
    pointer.dx=dx;pointer.dy=dy
    if(dx>=78&&dx>=dy){
      if(current)discard(current)
      else clearPointer()
      return
    }
    if(!current||current.mode!=='recording'||current.stopping)return
    if(dy>=56&&dy>dx){
      pointer.locked=true
      lockRecording()
    }else{
      const lift=Math.min(1,dy/56)
      host.style.setProperty('--lift',lift)
      button.style.setProperty('--rise',lift)
      host.style.setProperty('--pull',dx/78)
      button.style.setProperty('--pull-key',dx/78)
      host.classList.toggle('recSwipe',dx>27)
    }
  }
  function finish(){
    const t=current,p=pointer
    if(!p)return
    clearPointer()
    if(!t){toggleMode();return}
    host.classList.remove('recHold','recSwipe','recPress')
    if(p.locked||t.stopping)return
    // A release during permission capture must never leave the microphone on.
    if(t.mode==='requesting'){reset();return}
    if(t.mode==='recording'){
      if(performance.now()-t.start<minClip){reset();return}
      stop(t,true)
    }
  }
  function cancelPointer(e){
    if(pointer?.id!==e.pointerId)return
    if(pointer.locked)clearPointer()
    else reset()
  }
  function drag(e){
    if(pointer?.id!==e.pointerId)return
    move(Math.max(0,pointer.x-e.clientX),Math.max(0,pointer.y-e.clientY))
  }
  button.addEventListener('pointerdown',e=>{
    if(!e.isPrimary||e.button!==0||pointer||button.disabled)return
    ignoreClick=false
    if(current)return
    arm(e.pointerId,e.clientX,e.clientY)
    try{button.setPointerCapture(e.pointerId)}catch{}
  },options)
  button.addEventListener('pointermove',drag,options)
  button.addEventListener('pointerup',e=>{
    if(pointer?.id!==e.pointerId)return
    drag(e);finish()
  },options)
  button.addEventListener('pointercancel',cancelPointer,options)
  button.addEventListener('lostpointercapture',cancelPointer,options)
  button.addEventListener('contextmenu',e=>e.preventDefault(),options)
  const activation=e=>e.key===' '||e.key==='Enter'
  button.addEventListener('keydown',e=>{
    if(pointer?.id==='key'&&e.key==='ArrowUp'){
      e.preventDefault();move(0,56);return
    }
    if(!activation(e))return
    if(!current||pointer){
      e.preventDefault()
      if(!e.repeat&&!pointer)arm('key',0,0)
    }else if(e.repeat)e.preventDefault()
  },options)
  button.addEventListener('keyup',e=>{
    if(pointer?.id==='key'&&activation(e)){e.preventDefault();finish()}
  },options)
  button.addEventListener('blur',()=>cancelPointer({pointerId:'key'}),options)
  button.addEventListener('click',e=>{
    e.preventDefault()
    e.stopPropagation()
    if(e.detail&&ignoreClick){ignoreClick=false;return}
    const t=current
    if(pointer||t?.discard)return
    if(!t){toggleMode();return}
    if(t.mode==='requesting'){fail(t);return}
    if(t.mode==='exporting'){t.cancelExport?.();return}
    if(t.mode==='recording'){stop(t,host.classList.contains('recLocked'));return}
    if(t.mode==='preview')send(t)
  },options)
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden)return
    clearPointer()
    if(!current)return
    if(current.mode==='recording')stop(current)
    else if(current.mode==='requesting')fail(current)
    else if(current.discard)reset()
    else if(current.mode==='exporting')current.cancelExport?.()
    else if(current.media&&!current.media.paused)$('.recPlay')?.click()
  },options)
  window.addEventListener('pagehide',reset,options)
  return {
    active:()=>!!current||!!pointer,
    cancel:reset,
    destroy(){
      destroyed=true
      events.abort()
      reset()
      button.classList.remove('recKey')
      delete button.dataset.mode
      button.removeAttribute('aria-description')
      button.innerHTML=base
      if(label===null)button.removeAttribute('aria-label')
      else button.setAttribute('aria-label',label)
    }
  }
}

// Physical export for edited takes
// Re-encode just the selected intervals. No source file or unselected audio
// reaches the upload if a browser cannot decode, seek or finish an edit.
async function exportRecording(parts,{video=false,signal,onProgress}={}){
  const maxBytes=10*1024*1024
  const unsupported=()=>Error('Не удалось обработать запись в этом браузере.')
  const aborted=()=>new DOMException('Обработка отменена','AbortError')
  const check=()=>{if(signal?.aborted)throw aborted()}
  let progress=-1
  const report=value=>{
    check()
    if(value>progress){progress=value;onProgress?.(value);check()}
  }
  async function bounded(job,ms=12000){
    let timer,cancel
    try{
      return await Promise.race([job,new Promise((_,reject)=>{
        cancel=()=>reject(aborted())
        timer=setTimeout(()=>reject(unsupported()),ms)
        if(signal?.aborted)cancel()
        else signal?.addEventListener('abort',cancel,{once:true})
      })])
    }finally{
      clearTimeout(timer)
      signal?.removeEventListener('abort',cancel)
    }
  }
  function wav(samples,rate){
    const buffer=new ArrayBuffer(44+samples.length*2),view=new DataView(buffer)
    const put=(offset,text)=>{for(let i=0;i<text.length;i++)view.setUint8(offset+i,text.charCodeAt(i))}
    const u16=(offset,n)=>view.setUint16(offset,n,true)
    const u32=(offset,n)=>view.setUint32(offset,n,true)
    put(0,'RIFF');u32(4,buffer.byteLength-8);put(8,'WAVEfmt ');u32(16,16)
    u16(20,1);u16(22,1);u32(24,rate);u32(28,rate*2);u16(32,2);u16(34,16)
    put(36,'data');u32(40,buffer.byteLength-44)
    for(let i=0;i<samples.length;i++){
      view.setInt16(44+2*i,Math.round(Math.max(-32768,Math.min(32767,samples[i]*32768))),true)
    }
    return new File([buffer],'voice.wav',{type:'audio/wav'})
  }
  check()
  if(!Array.isArray(parts)||!parts.length)throw unsupported()
  let total=0
  const cuts=parts.map(({file,start,end,duration})=>{
    if(!file?.size||file.size>maxBytes||![start,end,duration].every(Number.isFinite)||
       start<0||start>=end||end>duration+.001||duration>(video?60:121)+.001)throw unsupported()
    const offset=total
    total+=end-start
    return {file,start,end,offset}
  })
  if(total>(video?60:120)+.001)throw Error('Запись слишком длинная.')
  let ctx,stream,audio,recorder,poll
  async function prepare(cut){
    const v=cut.player=document.createElement('video')
    v.muted=true;v.playsInline=true;v.preload='auto'
    cut.url=URL.createObjectURL(cut.file)
    await bounded(new Promise((resolve,reject)=>{
      v.onerror=()=>reject(unsupported())
      v.onloadeddata=()=>{
        if(!cut.start){resolve();return}
        v.onseeked=resolve
        try{v.currentTime=cut.start}catch{reject(unsupported())}
      }
      v.src=cut.url
    }))
    v.onerror=v.onloadeddata=v.onseeked=null
    if(!v.videoWidth||!v.videoHeight||v.seeking||Math.abs(v.currentTime-cut.start)>.04)throw unsupported()
  }
  try{
    report(0)
    const Offline=window.OfflineAudioContext||window.webkitOfflineAudioContext
    const Realtime=window.AudioContext||window.webkitAudioContext
    ctx=video?new Realtime():new Offline(1,1,32000)
    if(video)await bounded(ctx.resume())
    const rate=ctx.sampleRate,samples=new Float32Array(Math.round(total*rate))
    for(const cut of cuts){
      const bytes=await bounded(cut.file.arrayBuffer())
      const audioData=await bounded(ctx.decodeAudioData(bytes))
      const from=Math.ceil(cut.start*rate),to=Math.floor(cut.end*rate),offset=Math.round(cut.offset*rate)
      const pcm=audioData.getChannelData(0)
      if(from>=pcm.length||to<=from)throw unsupported()
      // The final sample block can be shorter than the wall-clock take.
      const piece=pcm.subarray(from,Math.min(to,from+samples.length-offset))
      samples.set(piece,offset)
      for(let i=0,edge=Math.min(Math.round(rate*.005),piece.length>>1);i<edge;i++){
        samples[offset+i]*=i/edge
        samples[offset+piece.length-1-i]*=i/edge
      }
      if(video)await prepare(cut)
      report((video ? .12 : .9)*((cut.offset+(cut.end-cut.start))/total))
    }
    if(!video){
      let top=0
      for(let i=0;i<samples.length;i++){const a=Math.abs(samples[i]);if(a>top)top=a}
      const gain=top>0?Math.min(1000,.9/top):1
      if(gain!==1)for(let i=0;i<samples.length;i++)samples[i]*=gain
      const file=wav(samples,rate)
      report(1)
      return file
    }
    const canvas=document.createElement('canvas')
    canvas.width=canvas.height=480
    const paint=canvas.getContext('2d',{alpha:false})
    if(!paint||!canvas.captureStream||typeof MediaRecorder==='undefined')throw unsupported()
    const draw=({player:v,start,end})=>{
      if(v.readyState<2||v.seeking||v.currentTime<start-.001||v.currentTime>=end)return
      const w=v.videoWidth,h=v.videoHeight,side=Math.min(w,h)
      paint.drawImage(v,(w-side)/2,(h-side)/2,side,side,0,0,480,480)
    }
    draw(cuts[0])
    stream=canvas.captureStream(24)
    const output=ctx.createMediaStreamDestination()
    stream.addTrack(output.stream.getAudioTracks()[0])
    audio=ctx.createBufferSource()
    audio.buffer=ctx.createBuffer(1,samples.length,rate)
    audio.buffer.copyToChannel(samples,0)
    audio.connect(output)
    const mimeType=['video/webm;codecs=vp8,opus','video/mp4','video/webm'].find(t=>MediaRecorder.isTypeSupported?.(t))
    const settings={audioBitsPerSecond:64000,videoBitsPerSecond:900000}
    if(mimeType)settings.mimeType=mimeType
    recorder=new MediaRecorder(stream,settings)
    const chunks=[]
    // All players were sought before encoding. The single audio clock keeps
    // consecutive takes aligned without introducing a gap to load the next one.
    await bounded(new Promise((resolve,reject)=>{
      let index=-1,finished=false
      recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
      recorder.onerror=()=>reject(unsupported())
      recorder.onstop=()=>finished?resolve():reject(unsupported())
      audio.onended=()=>{
        finished=true
        clearInterval(poll)
        if(recorder.state!=='inactive')recorder.stop()
      }
      recorder.start()
      const origin=ctx.currentTime
      audio.start(origin)
      const tick=()=>{
        try{
          const now=ctx.currentTime-origin
          if(now>=total)return
          if(index+1<cuts.length&&now>=cuts[index+1].offset){
            if(index>=0)cuts[index].player.pause()
            const v=cuts[++index].player
            v.onerror=()=>reject(unsupported())
            v.play().catch(()=>reject(unsupported()))
          }
          draw(cuts[index])
          report(.12+.87*now/total)
        }catch(error){reject(error)}
      }
      tick()
      poll=setInterval(tick,1000/30)
    }),Math.ceil(total*1000)+10000)
    const type=(recorder.mimeType||chunks[0]?.type||'').split(';')[0]
    const ext=type==='video/webm'?'webm':type==='video/mp4'?'mp4':''
    if(!chunks.length||!ext)throw unsupported()
    const file=new File(chunks,'round.'+ext,{type})
    if(file.size>maxBytes)throw Error('Видео больше 10 МБ. Сократите запись.')
    report(1)
    return file
  }catch(error){
    if(signal?.aborted)throw aborted()
    if(error instanceof DOMException||error instanceof TypeError)throw unsupported()
    throw error
  }finally{
    clearInterval(poll)
    if(recorder){
      recorder.onstop=recorder.onerror=recorder.ondataavailable=null
      if(recorder.state!=='inactive')try{recorder.stop()}catch{}
    }
    if(audio){
      audio.onended=null
      try{audio.stop()}catch{}
      audio.disconnect()
    }
    stream?.getTracks().forEach(track=>track.stop())
    for(const {player:v,url} of cuts){
      if(!v)continue
      v.onerror=v.onloadeddata=v.onseeked=null
      v.pause();v.removeAttribute('src');v.load()
      if(url)URL.revokeObjectURL(url)
    }
    if(video&&ctx)await ctx.close().catch(()=>{})
  }
}


// Defaults reference only existing direct rooms. Explicit saved folders, even [], always win.
function starterFolders(users,rooms,me){
 const roles=new Map(users.map(u=>[u.id,u.role]))
 const byRole={driver:[],op:[],star:[],owner:[]}
 for(const r of rooms){
   if(r.type!=='direct'||r.hidden||!r.members.includes(me))continue
   const role=roles.get(r.members.find(id=>id!==me))
   if(Object.hasOwn(byRole,role))byRole[role].push(r.id)
 }
 const folder=(id,name,include=[],types=[])=>({id,name,include,types,exclude:[],color:''})
 return [
   folder('f_driver','Водители',byRole.driver),
   folder('f_op','Операторы',byRole.op),
   folder('f_leads','Руководство',[...byRole.star,...byRole.owner]),
   folder('direct','Личные',[],['direct']),
   folder('group','Группы',[],['group'])
 ].filter(f=>f.types.length||f.include.length)
}

// Folder membership is a private projection over existing, accessible rooms.
function wireChatFolders({root,copyText,bar,signal,icon,esc,uid,title,face,unreadCount,haptic,motion,reduced,allowExternal,
 getData,refreshList,refresh,service,rails,announce,canPage,previewPage,disabled,ava,match,peer,openSent}){
 const all={id:'all',name:'Все',types:['direct','group'],include:[],exclude:[],color:''}
 const layout=root.querySelector('.layout'),rows=layout.querySelector('.rows')
 const doc=()=>getData(),version=()=>doc().folderVersion||0
 const folders=()=>doc().folders??starterFolders(doc().users,doc().rooms,doc().me)
 const active=()=>doc().rooms.filter(r=>!r.hidden&&!r.archived)
 const unread=r=>!!(r.manualUnread||unreadCount(r))
 const inFolder=(f,r)=>f.id==='all'||(!f.exclude.includes(r.id)&&(f.types.includes(r.type)||f.include.includes(r.id)))
 const byId=id=>id==='all'?all:folders().find(f=>f.id===id)
 const fresh=()=>({id:'f_'+uid(),name:'',types:[],include:[],exclude:[],color:''})
 const on=(el,type,fn,opts={})=>el.addEventListener(type,fn,{...opts,signal})
 const make=(key,label,glyph,cl='')=>'<button type="button" class="cursor-interaction '+cl+'" data-fd="'+esc(key)+'" aria-label="'+esc(label)+'">'+(glyph?icon(glyph,21):'')+'<span>'+esc(label)+'</span></button>'
 const tool=(key,label,glyph,cl='')=>'<button type="button" class="cursor-interaction fdTool '+cl+'" data-fd="'+key+'" aria-label="'+esc(label)+'">'+icon(glyph,22)+'</button>'
 const rail=bar.querySelector('.folderScroll'),lens=rail.querySelector('.fdLens'),add=bar.querySelector('.folderNew')
 // The scrolling track keeps the thumb, artwork and optics in one coordinate
 // space. Only the artwork changes when folders or unread badges change.
 const track=document.createElement('div'),strip=document.createElement('div')
 track.className='fdTrack';strip.className='tabItems'
 lens.classList.add('tabLens');lens.setAttribute('aria-hidden','true')
 lens.append(document.createElement('canvas'))
 track.append(lens,strip);rail.append(track)
 const thumb=wireTabLens({nav:rail,signal,haptic,initial:0,variable:true,scrollable:true})
 const edge=lens.cloneNode(true),glyph=document.createElement('span')
 edge.classList.remove('fdLens');glyph.append(...add.childNodes);add.append(edge,glyph)
 const optics=makeTabOptics(add,edge,glyph)
 const opaque=matchMedia('(prefers-reduced-transparency: reduce), (prefers-contrast: more)')
 function highlight(down){
   const up=down&&!reduced()&&!opaque.matches
   const w=add.clientWidth,h=add.clientHeight
   if(up&&w&&h)optics.prepare(w,h,.45)
   edge.style.setProperty('--lift',up?1:0)
   optics.paint(w/2,0,1,1,up ? .5 : 0)
 }
 on(add,'pointerdown',e=>{if(e.isPrimary&&e.button===0)highlight(true)})
 on(add,'keydown',e=>{if(e.key===' '||e.key==='Enter')highlight(true)})
 for(const event of ['pointerup','pointercancel','pointerleave','keyup','blur'])on(add,event,()=>highlight(false))
 let selected='all',onlyUnread=false,signature='',lastTab,lastFilter,session,overlay,press,suppress=0,busy=false,origin,editor,base,revision,owner
 const findTab=id=>Array.from(strip.children).find(b=>b.dataset.folder===id)
 // Soften cut-off labels without fading the glass rim or either end tab.
 function fadeEdges(){
   const left=rail.scrollLeft,width=rail.clientWidth
   track.style.setProperty('--fd-start',(left<=1?-16:left)+'px')
   track.style.setProperty('--fd-end',(left+width>=track.offsetWidth-1?track.offsetWidth+16:left+width)+'px')
 }
 on(rail,'scroll',fadeEdges,{passive:true})
 function position(center=false,animate=false){
   const b=findTab(selected)
   if(!b||!bar.offsetWidth)return
   const overflow=track.offsetWidth>rail.clientWidth+1
   rail.classList.toggle('canScroll',overflow)
   if(overflow)fadeEdges()
   thumb.select(Array.from(strip.children).indexOf(b),animate&&!turn?.drag)
   if(center&&overflow){
     const left=b.offsetLeft+strip.offsetLeft-(rail.clientWidth-b.offsetWidth)/2
     rail.scrollTo({left,behavior:reduced()?'instant':'smooth'})
   }
 }
 const observer=new ResizeObserver(()=>position(true));observer.observe(rail)
 function render(rooms,hidden){
   if(owner&&owner!==doc().me)reset()
   const fs=folders()
   if(turn&&(hidden||!byId(selected)))clearTurn()
   if(!byId(selected)){selected='all';onlyUnread=false}
   const chosen=hidden?all:byId(selected)
   bar.hidden=hidden
   if(!bar.hidden){
     const parts=[all,...fs].map(f=>{
       const list=rooms.filter(r=>unread(r)&&inFolder(f,r)),n=list.length
       const badge=n?'<b class="'+(list.some(r=>!r.muted)?'':'silent')+'">'+(n>99?'99+':n)+'</b>':''
       const name=esc(f.name)
       return '<button type="button" class="cursor-interaction fdTab" data-folder="'+esc(f.id)+'" data-action="kind:'+esc(f.id)+'" aria-haspopup="menu" aria-label="'+name+(n?', с непрочитанными · '+n:'')+'"><span class="ell">'+name+'</span>'+badge+'</button>'
     }).join('')
     const changed=parts!==signature
     if(changed){
       const left=rail.scrollLeft
       signature=parts
       cancel();strip.innerHTML=parts
       rail.scrollLeft=left
     }
     for(const b of strip.children){
       const current=selected===b.dataset.folder
       b.setAttribute('aria-pressed',String(current))
       b.classList.toggle('fdFiltered',current&&onlyUnread)
     }
     if(changed||lastTab!==selected||lastFilter!==onlyUnread){
       position(lastTab!==selected,lastTab!=null&&lastTab!==selected)
       lastTab=selected;lastFilter=onlyUnread
     }
   }
   return project(chosen,rooms,hidden,onlyUnread)
 }
 // Preview the same accessible rooms without changing selection, unread counts or edit state.
 function project(chosen,rooms,hidden=false,onlyUnread=false){
   const content=rooms.filter(r=>inFolder(chosen,r))
   const tag=r=>{
     if(hidden)return ''
     const f=chosen.color?chosen:chosen.id==='all'?folders().find(o=>o.color&&inFolder(o,r)):null
     return f?'<span class="fdLabel ell" data-tint="'+esc(f.color)+'">'+esc(f.name)+'</span>':''
   }
   return {id:chosen.id,list:onlyUnread&&!hidden?content.filter(unread):content,tag,onlyUnread:!hidden&&onlyUnread}
 }
 // A horizontal gesture begins on the content of a row. Its outer
 // quarters remain available for the conversation's own actions.
 let turn
 const offset=x=>'translate3d('+x+'px,0,0)'
 const ready=()=>!disabled()&&!overlay&&!busy&&canPage()&&!bar.hidden&&!rows.closest('[inert]')&&!!rows.clientWidth
 function clearTurn(){
   if(!turn)return
   const t=turn
   turn=null
   thumb.restore()
   t.thumb?.cancel()
   t.anim?.cancel()
   t.other?.cancel()
   t.layer?.remove()
   rows.style.transform=''
 }
 // A temporary page has the same viewport and scroll range as the real
 // list. Strip all action targets before inserting it into the document.
 function stage(t,content,top,archive){
   const layer=t.layer||document.createElement('div')
   layer.className='fdAdjacent'+(archive?' hasArchive':'')
   layer.inert=true
   layer.setAttribute('aria-hidden','true')
   layer.style.top=rows.offsetTop+'px'
   layer.style.height=rows.clientHeight+'px'
   layer.style.paddingBottom=getComputedStyle(rows).paddingBottom
   for(const node of content.querySelectorAll('[data-action],[data-rid],[data-key]')){
     node.removeAttribute('data-action');node.removeAttribute('data-rid');node.removeAttribute('data-key')
   }
   layer.replaceChildren(content)
   if(!t.layer){t.layer=layer;rows.after(layer)}
   layer.scrollTop=top
 }
 function preview(t,id){
   const {html,top,hasArchive}=previewPage(project(byId(id),active()))
   const template=document.createElement('template')
   template.innerHTML=html
   stage(t,template.content,top,hasArchive)
 }
 // Keep a picture of the visible portion only. The original, live nodes
 // are returned to their own folder's cache by refreshList().
 function outgoing(t){
   const copy=document.createDocumentFragment(),top=rows.getBoundingClientRect().top
   for(const child of rows.children){
     const rect=child.getBoundingClientRect()
     if(rect.bottom<=top)continue
     if(rect.top>=top+rows.clientHeight)break
     const item=child.cloneNode(true)
     item.style.cssText='position:absolute;left:0;right:0;top:'+(rect.top-top)+'px'
     for(const tools of item.querySelectorAll('.swActions'))tools.remove()
     copy.append(item)
   }
   stage(t,copy,0,rows.classList.contains('hasArchive'))
 }
 function select(id,filter){
   selected=id;onlyUnread=filter
   rails.close();refreshList();haptic()
 }
 // Incoming and outgoing pages travel together, using the same signed
 // width and the same easing for a tab press, a swipe or a cancelled drag.
 function slide(t,commit){
   const edge=t.direction*t.width
   const from=t.dx-(commit?edge:0)
   if(commit){
     if(!reduced()&&from)outgoing(t)
     select(t.id,t.filter||false)
   }
   rows.style.transform=''
   if(reduced()||!from||turn!==t)return clearTurn()
   const duration=commit?(t.drag?255:310):215
   const move=(node,end)=>motion(node,[{transform:offset(from+end)},{transform:offset(end)}],duration,{easing:'cubic-bezier(.22,.74,.24,1)'})
   if(t.layer){
     const end=commit?edge:-edge
     t.layer.style.transform=offset(end)
     t.other=move(t.layer,end)
   }
   t.anim=move(rows,0)
   if(!t.anim)return clearTurn()
   if(t.drag)t.thumb=thumb.scrub(-from/t.width,t.anim)
   const done=()=>{if(turn===t)clearTurn()}
   t.anim.finished.then(done,done)
 }
 const pager={
   reset:clearTurn,
   start(d){
     if(d.scroll!==rows||!ready()||!folders().length)return false
     clearTurn()
     const bounds=rows.getBoundingClientRect(),at=(d.startX-bounds.left)/bounds.width
     if(d.chat&&(at<.26||at>.74))return false
     rails.close()
     const ids=['all',...folders().map(f=>f.id)]
     turn=d.turn={width:bounds.width,ids,index:ids.indexOf(selected),rev:version(),start:selected,dx:0,direction:0,drag:true}
     return true
   },
   move(d,x){
     const t=d.turn
     if(t!==turn)return
     if(!ready()||t.start!==selected||t.rev!==version())return clearTurn()
     const sign=t.direction=Math.sign(x),id=sign?t.ids[t.index-sign]:undefined
     if(t.id!==id){
       t.id=id
       if(id&&!reduced())preview(t,id)
       else {t.layer?.remove();t.layer=null}
     }
     t.dx=sign*(id?Math.min(t.width,Math.abs(x)):32*(1-Math.exp(-Math.abs(x)/115)))
     if(reduced())return
     thumb.scrub(-t.dx/t.width)
     rows.style.transform=offset(t.dx)
     if(t.layer)t.layer.style.transform=offset(t.dx-sign*t.width)
   },
   end(d){
     const t=d.turn
     if(t!==turn)return
     if(!ready()||t.start!==selected||t.rev!==version())return clearTurn()
     slide(t,t.id&&Math.abs(t.dx)>=Math.min(96,t.width*.21))
   }
 }
 function choose(id,filter=false){
   if(!byId(id))return
   clearTurn()
   const order=['all',...folders().map(f=>f.id)]
   const direction=Math.sign(order.indexOf(selected)-order.indexOf(id))
   if(!direction||!ready()||reduced())return select(id,filter)
   turn={id,filter,direction,width:rows.getBoundingClientRect().width,dx:0}
   slide(turn,true)
 }
 function release(){
   session?.abort();session=null;editor=null
   overlay?.remove();overlay=null
 }
 function close(){
   if(!overlay)return false
   release();layout.inert=false
   if(origin?.isConnected)origin.focus({preventScroll:true})
   origin=null;base=null;owner=null
   return true
 }
 function reset(){
   clearTurn()
   close();clearTimeout(press?.timer);press=null;suppress=0;busy=false;selected='all';onlyUnread=false
   thumb.reset();signature='';lastTab=null;rail.scrollLeft=0
 }
 function back(){
   if(!overlay)return false
   if(busy)return true
   if(editor){editor.back();return true}
   return close()
 }
 function layer(type,html='',anchor){
   if(!overlay){
     base=folders().slice();revision=version();owner=doc().me
     origin=anchor||focusedNode();layout.inert=true
   }else release()
   session=new AbortController()
   const el=overlay=document.createElement('div')
   el.className='fdLayer fd-'+type
   el.innerHTML=html;root.append(el)
   // A delayed click from the tab's long press can hit this new layer on release.
   // Only a new press inside the menu, or keyboard input, may activate an item.
   let awaitingPress=type==='context'
   el.onpointerdown=()=>{awaitingPress=false}
   el.onclick=e=>{
     e.stopPropagation()
     if(awaitingPress&&e.detail){e.preventDefault();el.querySelector('button:enabled')?.focus({preventScroll:true});return}
     if(busy||el!==overlay)return
     if(e.target===el&&!editor){back();return}
     const b=e.target.closest('button[data-fd]')
     if(b)dispatch(b.dataset.fd,b)
   }
   el.onkeydown=e=>{
     if(e.key==='Escape'&&!editor){e.preventDefault();e.stopPropagation();back()}
   }
   return el
 }
 const errorText=e=>e?.status===409?'Папки изменились на другом устройстве. Откройте настройки заново.':e?.message||'Не удалось сохранить. Попробуйте ещё раз.'
 async function execute(fn){
   if(busy||!overlay)return
   const current=overlay
   const hint=overlay.querySelector('.fdError')
   if(hint)hint.hidden=true
   busy=true;current.setAttribute('aria-busy','true')
   try{await fn()}
   catch(e){
     if(current!==overlay)return
     if(e.status===409)await refresh(true).catch(()=>{})
     if(current!==overlay)return
     if(hint){hint.hidden=false;hint.textContent=errorText(e)}
     else{close();announce(errorText(e))}
   }finally{busy=false;current.removeAttribute('aria-busy')}
 }
 async function request(op,extra,reload=false){
   const current=overlay,actor=owner
   const result=await service.act({op,...extra,version:revision})
   if(!current||current!==overlay||signal.aborted||actor!==doc().me)return
   if(reload)await refresh(true)
   if(current===overlay&&!signal.aborted&&actor===doc().me)return result
 }
 async function commit(list,select=selected){
   if(list.length>30)throw Error('Можно создать до 30 папок')
   const saved=await request('setFolders',{folders:list},true)
   if(!saved)return
   close();choose(select,select===selected&&onlyUnread)
 }
 function edit(f,mode){
   const el=layer('editor')
   motion(el,[{opacity:.55,transform:'translateY(38px)'},{opacity:1,transform:'none'}],260)
   const save=async next=>{
     if(el!==overlay||busy)return
     busy=true
     try{
       const list=mode==='create'?[...base,next]:base.map(x=>x.id===f.id?next:x)
       await commit(list,next.id)
     }catch(err){
       if(err.status===409)await refresh(true).catch(()=>{})
       throw Error(errorText(err))
     }finally{busy=false}
   }
   editor=openFolderEditor({container:el,folder:{...f,types:[...f.types],include:[...f.include],exclude:[...f.exclude]},rooms:active(),mode,signal:session.signal,
     title,face,icon,esc,motion,haptic,save,back:()=>{if(!busy)close()}})
 }
 let focusId='all'
 function menu(id,anchor){
   if(overlay||disabled()||!byId(id))return
   thumb.reset();focusId=id;rails.close()
   const f=byId(id),list=active().filter(r=>inFolder(f,r))
   const muted=list.length&&list.every(r=>r.muted)
   const unreadOnly=selected===id&&onlyUnread
   const items=id==='all'?make('create','Новая папка','FolderNew')+make('import','Добавить по коду','Link'):
     make('edit','Изменить папку','SquarePen')+make('add','Добавить чаты','Plus')
   const main=items+make('read','Прочитать всё','FolderRead')+make(muted?'unmute':'mute',muted?'Включить звук':'Выключить звук','Bell'+(muted?'':'Off'))+
     make('unread',unreadOnly?'Показать все чаты':'Только непрочитанные','UnreadChat')+
     (id==='all'?'':make('share','Поделиться','Link')+make('remove','Удалить папку','Trash2','fdRed'))
   const el=layer('context','<div role="menu" class="fdMenu" aria-label="'+esc(f.name)+'">'+main+'<hr>'+make('manage','Порядок папок','Order')+'</div>',anchor)
   const box=el.firstChild
   if(!list.length)box.querySelector('[data-fd=unmute],[data-fd=mute]').disabled=true
   if(!list.some(unread))box.querySelector('[data-fd=read]').disabled=true
   for(const node of box.querySelectorAll('button'))node.setAttribute('role','menuitem')
   const place=()=>{
     const a=anchor.getBoundingClientRect(),r=el.getBoundingClientRect(),w=box.offsetWidth,h=box.offsetHeight
     const x=Math.max(9,Math.min(r.width-w-9,a.left-r.left+a.width/2-w*.38))
     const y=Math.max(9,Math.min(r.height-h-9,a.bottom-r.top+6))
     box.style.left=x+'px';box.style.top=y+'px';box.style.transformOrigin=Math.max(12,Math.min(w-12,a.left-r.left+a.width/2-x))+'px top'
   }
   place();const size=new ResizeObserver(place);size.observe(el)
   session.signal.addEventListener('abort',()=>size.disconnect(),{once:true})
   motion(box,[{opacity:.12,transform:'scale(.78)'},{opacity:1,transform:'none'}],215)
   box.querySelector('button').focus({preventScroll:true})
   box.onkeydown=e=>{
     if(!['ArrowDown','ArrowUp'].includes(e.key))return
     const opts=Array.from(box.querySelectorAll('button:enabled'))
     e.preventDefault();opts[(opts.indexOf(focusedNode())+(e.key==='ArrowDown'?1:-1)+opts.length)%opts.length]?.focus()
   }
   haptic()
 }
 function sheet(title,body,save=''){
   const header='<div class="fdHead">'+tool('cancel','Отмена','X')+'<h2 class="ell">'+esc(title)+'</h2>'+(save?tool(save,'Готово','Check','fdAccent'):'<i></i>')+'</div>'
   const el=layer('sheet','<section class="fdSheet" role="dialog" aria-modal="true" aria-label="'+esc(title)+'">'+header+'<div class="fdContent scroll">'+body+'<p class="fdError" role="alert" hidden></p></div></section>')
   motion(el.firstChild,[{opacity:.5,transform:'translateY(45px)'},{opacity:1,transform:'none'}],265)
   el.querySelector('button').focus({preventScroll:true})
   return el
 }
 let order=[]
 function manage(){
   order=folders().slice()
   const el=sheet('Папки чатов','<div class="fdGroup">'+make('create','Новая папка','FolderNew')+make('import','Добавить по коду','Link')+'</div><div class="fdOrder fdGroup"></div>','reorder')
   const group=el.querySelector('.fdOrder')
   order.forEach(f=>{
     const node=document.createElement('div')
     node.className='fdOrderLine'
     node.dataset.key=f.id
     node.innerHTML='<i data-tint="'+esc(f.color)+'"></i>'+make('change:'+f.id,f.name,'')+tool('up','Переместить выше','ChevronUp')+tool('down','Переместить ниже','ChevronDown')+tool('drag','Перетащите для изменения порядка','Grip')
     group.append(node)
   })
   const sync=()=>{
     const items=Array.from(group.children)
     order=items.map(b=>base.find(f=>f.id===b.dataset.key))
     items.forEach((b,i)=>{
       b.querySelector('[data-fd=up]').disabled=i===0
       b.querySelector('[data-fd=down]').disabled=i===items.length-1
     })
   }
   sync()
   const move=(b,next)=>{
     const before=new Map(Array.from(group.children,n=>[n,n.offsetTop]))
     if(next.offsetTop<b.offsetTop)next.before(b);else next.after(b)
     sync()
     for(const [n,y] of before)if(n.offsetTop!==y&&!n.classList.contains('held'))motion(n,[{transform:'translateY('+(y-n.offsetTop)+'px)'},{transform:'none'}],195)
   }
   let drag
   group.onclick=e=>{
     const b=e.target.closest('[data-fd=up],[data-fd=down]')
     if(!b||busy)return
     const row=b.parentNode
     const next=b.dataset.fd==='up'?row.previousElementSibling:row.nextElementSibling
     if(next){move(row,next);const dest=row.querySelector('[data-fd='+b.dataset.fd+']:enabled')||row.querySelector('button');dest.focus({preventScroll:true})}
   }
   group.onpointerdown=e=>{
     const b=e.target.closest('[data-fd=drag]')
     if(!b||e.button!==0||busy)return
     const row=b.parentNode
     group.setPointerCapture(e.pointerId)
     drag={row,id:e.pointerId,start:e.clientY-row.getBoundingClientRect().top}
     row.classList.add('held');haptic()
   }
   group.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const b=drag.row,y=e.clientY-drag.start,scroll=group.parentNode,rect=scroll.getBoundingClientRect()
     if(e.clientY<rect.top+30)scroll.scrollTop-=10
     if(e.clientY>rect.bottom-30)scroll.scrollTop+=10
     // Sibling boxes animate after swapping. Hit-test their stable layout slots.
     const top=group.getBoundingClientRect().top
     const hit=Array.from(group.children).find(n=>n!==b&&Math.abs(top+n.offsetTop-y)<n.offsetHeight*.50)
     if(hit)move(b,hit)
     b.style.transform='none';b.style.transform='translateY('+(y-b.getBoundingClientRect().top)+'px)'
   }
   group.onpointerup=group.onpointercancel=group.onlostpointercapture=()=>{
     if(!drag)return
     const b=drag.row,from=b.style.transform
     drag=null;b.style.transform='';b.classList.remove('held')
     motion(b,[{transform:from||'none'},{transform:'none'}],165)
   }
 }
 async function share(){
   const data=await request('shareFolder',{folder:focusId})
   if(!data)return
   const el=sheet('Поделиться папкой','<h3>'+esc(byId(focusId).name)+'</h3>'+
     '<input class="fdCode" aria-label="Код папки" readonly value="'+esc(data.code)+'">'+
     make('copy',allowExternal?'Скопировать код':'Выделить код','Copy','fdPrimary')+
     make('send','Отправить в чат','Forward','fdPrimary fdSend'))
   el.querySelector('input').onclick=e=>e.target.select()
 }
 function recipientPicker(code){
   const {rooms,users,me}=doc()
   const targets=new Map(),direct=new Set()
   const chats=rooms.filter(r=>!r.hidden).sort((a,b)=>(b.pinnedAt||0)-(a.pinnedAt||0)||(b.messages.at(-1)?.ts||0)-(a.messages.at(-1)?.ts||0))
   for(const r of chats){
     const user=r.type==='direct'?peer(r):null
     if(user)direct.add(user.id)
     targets.set('room:'+r.id,{chat:r,user,name:title(r),room:r.id})
   }
   for(const user of users){
     if(user.id!==me&&!user.extra&&!user.aside&&!direct.has(user.id))targets.set('user:'+user.id,{user,name:user.name})
   }
   const el=sheet('Отправить в чат',
     '<label class="fdFind">'+icon('Search',19)+'<input type="search" class="fdRecipientSearch" placeholder="Чаты и сотрудники" aria-label="Поиск чатов и сотрудников" autocomplete="off"></label>'+
     '<div class="fdTargets scroll" role="group" aria-label="Получатель"></div>'+
     make('confirmSend','Отправить','Forward','fdPrimary fdSend'))
   el.classList.add('fd-picker')
   const search=el.querySelector('input'),list=el.querySelector('.fdTargets')
   const submit=el.querySelector('[data-fd=confirmSend]'),hint=el.querySelector('.fdError')
   let picked=null
   function select(target){
     picked=target
     for(const b of list.querySelectorAll('button'))b.setAttribute('aria-pressed',String(targets.get(b.dataset.target)===target))
     submit.disabled=!target
     const label=target?'Отправить · '+target.name:'Отправить'
     submit.setAttribute('aria-label',label)
     submit.querySelector('span').textContent=label
     hint.hidden=true
   }
   function draw(){
     const q=search.value.trim()
     let html='',staff=false,keep=false
     for(const [key,target] of targets){
       const {chat,user,name}=target
       if(q&&!(user?staffMatch(user,q,match):match(name,q)))continue
       if(!chat&&!staff){staff=true;html+='<h3>Сотрудники</h3>'}
       if(target===picked)keep=true
       const label=user?(user.username?'@'+user.username.replace(/^@/,''):'Личный чат'):'Группа'
       html+='<button type="button" class="fdTarget cursor-interaction" data-target="'+esc(key)+'">'+
         (chat?face(chat,42):ava(user,42))+'<span><strong class="ell">'+esc(name)+'</strong><small class="ell">'+esc(label)+(chat?.archived?' · В архиве':'')+'</small></span>'+
         '<i aria-hidden="true">'+icon('Check',15)+'</i></button>'
     }
     list.innerHTML=html||'<p role="status">Ничего не найдено</p>'
     list.scrollTop=0
     select(keep?picked:null)
   }
   search.oninput=draw
   list.onclick=e=>{
     const b=e.target.closest('button[data-target]')
     if(!b||busy)return
     select(targets.get(b.dataset.target));haptic()
   }
   submit.onclick=e=>{
     e.stopPropagation()
     if(!picked||busy)return
     const target=picked
     execute(async()=>{
       search.disabled=submit.disabled=true
       try{
         if(!target.room){
           const created=await request('direct',{user:target.user.id})
           if(!created)return
           target.room=created.room
         }
         // Retry this delivery with the same nonce even if only the refresh failed.
         target.nonce=target.nonce||uid()
         const sent=await request('send',{room:target.room,nonce:target.nonce,folderCode:code},true)
         if(!sent)return
         close();openSent(sent.room);announce('Папка отправлена')
       }finally{search.disabled=submit.disabled=false}
     })
   }
   draw()
 }
 function confirmRemoval(){
   sheet('Удалить папку?','<h3>'+esc(byId(focusId).name)+'</h3><p>Все чаты и сообщения сохранятся.</p>'+make('delete','Удалить папку','Trash2','fdRed fdPrimary'))
 }
 function importer(){
   const el=sheet('Добавить по коду','<input class="fdCode" aria-label="Код папки" placeholder="Код папки" maxlength="64" autocomplete="off" autocapitalize="off">'+make('preview','Посмотреть папку','ChevronRight','fdPrimary'))
   el.querySelector('input').focus()
   el.querySelector('input').onkeydown=e=>{if(e.key==='Enter')dispatch('preview')}
 }
 function dispatch(key,b){
   const f=byId(focusId)
   if(key==='cancel'){back();return}
   if(key==='create'){edit(fresh(),'create');return}
   if(key.startsWith('change:')){const item=byId(key.slice(7));if(item)edit(item,'edit');return}
   if(key==='manage'){manage();return}
   if(key==='import'){importer();return}
   if(key==='preview'){
     execute(async()=>{
       const code=overlay.querySelector('.fdCode').value.trim()
       if(!code)throw Error('Введите код папки')
       const data=await request('previewFolder',{code})
       if(!data)return
       if(byId(data.folderId)){close();choose(data.folderId);return}
       edit({...data.folder,id:data.folderId},'create')
     });return
   }
   if(key==='copy'){
     const input=overlay.querySelector('.fdCode'),hint=overlay.querySelector('.fdError')
     hint.hidden=true
     if(!allowExternal){input.focus();input.select();return}
     copyText(b,input.value,t=>{hint.textContent=t;hint.hidden=false;input.select()})
     return
   }
   if(key==='send'){recipientPicker(overlay.querySelector('.fdCode').value);return}
   if(key==='reorder'){
     if(order.every((x,i)=>x.id===base[i]?.id))close()
     else execute(()=>commit(order))
     return
   }
   if(!f)return
   if(key==='edit'||key==='add'){edit(f,key);return}
   if(key==='read'||key==='mute'||key==='unmute'){
     execute(async()=>{
       if(!await request('folderAction',{folder:f.id,action:key},true))return
       close()
       announce(key==='read'?'Все чаты отмечены прочитанными':key==='mute'?'Звук выключен':'Звук включён')
     });return
   }
   if(key==='unread'){close();choose(f.id,selected!==f.id||!onlyUnread);return}
   if(key==='remove'){confirmRemoval();return}
   if(key==='delete')execute(()=>commit(base.filter(x=>x.id!==f.id),selected===f.id?'all':selected))
   if(key==='share')execute(share)
 }
 function tab(id){
   if(overlay||disabled())return
   if(id!==selected)choose(id)
   else if(onlyUnread)choose(id,false)
   else menu(id,findTab(id))
 }
 function cancel(){clearTimeout(press?.timer);press=null}
 on(rail,'pointerdown',e=>{
   const b=e.target.closest('[data-folder]')
   if(!b||e.button!==0||!e.isPrimary)return
   cancel();suppress=0
   press={x:e.clientX,y:e.clientY,left:rail.scrollLeft}
   press.timer=setTimeout(()=>{if(b.isConnected){suppress=performance.now()+650;menu(b.dataset.folder,b)}cancel()},430)
 })
 on(rail,'pointermove',e=>{
   if(!press)return
   const dx=e.clientX-press.x
   if(Math.hypot(dx,e.clientY-press.y)>=4){
     clearTimeout(press.timer)
     if(rail.classList.contains('canScroll')&&e.pointerType==='mouse'&&e.buttons===1){
       rail.setPointerCapture(e.pointerId);rail.scrollLeft=press.left-dx;suppress=performance.now()+350
     }
   }
 })
 for(const event of ['pointerup','pointercancel','lostpointercapture','pointerleave'])on(rail,event,cancel)
 on(window,'blur',cancel)
 on(document,'keydown',e=>{if(e.key==='Escape')cancel()},{capture:true})
 on(rail,'click',e=>{if(e.detail&&performance.now()<suppress){e.preventDefault();e.stopImmediatePropagation()}}, {capture:true})
 on(rail,'contextmenu',e=>{
   const b=e.target.closest('[data-folder]');if(!b)return
   e.preventDefault();cancel();menu(b.dataset.folder,b)
 })
 on(rail,'keydown',e=>{
   if(e.key==='ContextMenu'||e.key==='F10'&&e.shiftKey){e.preventDefault();menu(e.target.dataset.folder,e.target)}
 })
 on(rail,'wheel',e=>{
   if(!e.deltaX&&e.deltaY&&!e.ctrlKey&&rail.classList.contains('canScroll')){rail.scrollLeft+=e.deltaY;e.preventDefault()}
 },{passive:false})
 on(add,'click',e=>{e.stopPropagation();highlight(false);if(!disabled()){rails.close();manage()}})
 signal.addEventListener('abort',()=>{reset();observer.disconnect()},{once:true})
 return {back,close,reset,tab,choose,render,pager,turning:()=>!!turn,active:()=>!!overlay}
}

function openFolderEditor({container,folder,rooms,mode,signal,title,face,icon,esc,motion,haptic,save,back}){
 const find=s=>container.querySelector(s)
 const groups={direct:'Личные чаты',group:'Группы'}
 const colors={'':['Без цвета','transparent'],blue:['Синий','#3299ff'],green:['Зелёный','#4ecc83'],orange:['Оранжевый','#ffa443'],red:['Красный','#ff6262'],purple:['Фиолетовый','#ad82fa'],cyan:['Бирюзовый','#4ed2dc'],pink:['Розовый','#fa75ad']}
 const emoji=['💼','🏠','🚗','📦','📋','📌','💬','⭐','💡','🤝','🎯','💎','❤️','🔥','⚡','🌙']
 const smile='<svg viewBox="0 0 24 24" width="23" height="23" stroke="currentColor" stroke-width="1.7" fill="none" stroke-linecap="round"><circle cx="12" cy="12" r="9.5"/><path d="M8.2 14a4.5 4.5 0 0 0 7.6 0M9 9.5v.7m6-.7v.7"/></svg>'
 const key=s=>String(s).toLowerCase().replaceAll('ё','е')
 const catalog=rooms.map(r=>({r,label:title(r),type:r.type==='group'?'group':'direct'}))
 const byId=new Map(catalog.map(row=>[row.r.id,row]))
 const clone=f=>({types:new Set(f.types),include:new Set(f.include),exclude:new Set(f.exclude)})
 let draft=clone(folder),color=folder.color||'',pick=null,section='',busy=false
 const more={include:false,exclude:false}
 const button=(action,cls,content,label='',attr='')=>'<button type="button" class="cursor-interaction fe'+cls+'" data-fe="'+esc(action)+'"'+(label?' aria-label="'+esc(label)+'"':'')+' '+attr+'>'+content+'</button>'
 function bar(heading,picker){
  return '<div class="feBar">'+button('back','Round',icon(picker&&mode!=='add'?'ChevronLeft':'X',22),picker&&mode!=='add'?'Назад':'Отменить')+'<h2>'+esc(heading)+'</h2>'+button(picker?'apply':'save','Round feDone',icon('Check',24),picker?'Готово':'Сохранить')+'</div><div class="feError" role="alert" hidden></div>'
 }
 const block=(id,label)=>'<section><h3>'+label+'</h3><div class="feGroup">'+button(id,'Row feAdd',icon('Plus',22)+'<span>'+(id==='include'?'Добавить чаты':'Исключить чаты')+'</span>')+'<div class="feRows" data-fe-list="'+id+'"></div></div></section>'
 const header=mode==='create'?'Новая папка':'Изменить папку'
 container.innerHTML='<div class="fePage feEditor">'+bar(header,false)+
 '<div class="feBody"><div class="feInner"><section><h3>Название папки</h3><div class="feGroup"><div class="feField"><input class="feName" aria-label="Название папки" autocomplete="off" placeholder="Название" enterkeyhint="done"><span class="feCount"></span>'+
 button('emoji','Smile',smile,'Эмодзи','aria-expanded="false"')+'</div><div class="feGlyphs" hidden>'+emoji.map((e,i)=>button('glyph:'+i,'Glyph',e)).join('')+'</div></div></section>'+
 block('include','Чаты в папке')+block('exclude','Исключения')+
 '<section><h3>Цвет метки</h3><div class="feGroup feColors">'+Object.entries(colors).map(([id,[label,tone]])=>button('color:'+id,'Color','<span style="--fe-tone:'+tone+'">'+icon(id?'Check':'X',17)+'</span>',label)).join('')+'</div></section></div></div></div>'+
 '<div class="fePage fePicker" hidden><div class="feTop"></div><div class="feFind"><div class="feField">'+icon('Search',19)+'<input class="feSearch" autocomplete="off" aria-label="Поиск чатов" placeholder="Поиск" enterkeyhint="search">'+button('clear','Clear',icon('X',16),'Очистить поиск','hidden')+'</div></div><div class="feBody"><div class="feInner"></div></div></div>'
 const editor=find('.feEditor'),picker=find('.fePicker'),name=find('.feName'),search=find('.feSearch'),glyphs=find('.feGlyphs')
 name.value=folder.name||''
 function problem(text=''){
  const box=(pick?picker:editor).querySelector('.feError')
  box.textContent=text
  box.hidden=!text
 }
 function valid(){
  const n=Array.from(name.value.trim()).length
  find('.feCount').textContent=n>=25?n+'/32':''
  name.setAttribute('aria-invalid',n>32)
  find('.feEditor .feDone').disabled=!n||n>32||busy
  if(n>32)problem('Сократите название до 32 символов.')
 }
 function paintColor(){
  editor.querySelectorAll('.feColor').forEach(el=>el.setAttribute('aria-pressed',el.dataset.fe==='color:'+color))
 }
 function openEmoji(show){
  glyphs.hidden=!show
  find('.feSmile').setAttribute('aria-expanded',show)
  if(show)motion(glyphs,[{opacity:0,transform:'translateY(-8px)'},{opacity:1,transform:'none'}],210)
 }
 function typeIcon(t){
  return '<span class="feType">'+icon(t==='direct'?'UserRound':'UsersRound',22)+'</span>'
 }
 function rows(which){
  const list=find('[data-fe-list="'+which+'"]')
  const entries=[]
  if(which==='include')for(const t of draft.types)entries.push(['removeType:'+t,()=>typeIcon(t),groups[t]])
  for(const id of draft[which]){
   const row=byId.get(id)
   if(row)entries.push(['remove:'+which+':'+id,()=>face(row.r,36),row.label])
  }
  list.innerHTML=entries.slice(0,more[which]?undefined:4).map(([act,img,label])=>'<div class="feRow">'+button(act,'Minus','<span></span>','Убрать '+label)+img()+'<span class="feLabel">'+esc(label)+'</span></div>').join('')+
   (entries.length>4?button('more:'+which,'Row feMore',icon(more[which]?'ChevronUp':'ChevronDown',19)+(more[which]?'Свернуть':'Показать ещё '+(entries.length-4))):'')
 }
 function render(){
  valid()
  rows('include')
  rows('exclude')
  paintColor()
 }
 function selected(row){
  const id=row.r.id
  return section==='exclude'?pick.exclude.has(id):!pick.exclude.has(id)&&(pick.include.has(id)||pick.types.has(row.type))
 }
 function choice(act,img,label,on){
  return button(act,'Row feChoice',img+'<span class="feLabel">'+esc(label)+'</span><span class="feTick">'+icon('Check',16)+'</span>','','aria-pressed="'+on+'"')
 }
 function listPicker(){
  const query=key(search.value.trim())
  const filtered=catalog.filter(row=>key(row.label).includes(query))
  const types=section==='include'&&!query
  const typeRows=types?'<section><h3>Типы чатов</h3><div class="feGroup">'+Object.keys(groups).map(t=>choice('type:'+t,typeIcon(t),groups[t],pick.types.has(t))).join('')+'</div></section>':''
  const roomRows=filtered.map(row=>choice('room:'+row.r.id,face(row.r,40),row.label,selected(row))).join('')
  find('.feClear').hidden=!search.value
  find('.fePicker .feInner').innerHTML=typeRows+'<section><h3>Чаты</h3>'+(roomRows?'<div class="feGroup">'+roomRows+'</div>':'<div class="feEmpty">'+(query?'Ничего не найдено':'Пока нет чатов')+'</div>')+'</section>'
  find('.fePicker .feBody').scrollTop=0
 }
 function refreshTicks(){
  picker.querySelectorAll('.feChoice').forEach(el=>{
   const [action,id]=split(el.dataset.fe)
   const on=action==='type'?pick.types.has(id):selected(byId.get(id))
   if(el.getAttribute('aria-pressed')!==String(on))el.setAttribute('aria-pressed',on)
  })
 }
 function showPicker(which){
  openEmoji(false)
  section=which
  pick=clone(draft)
  find('.feTop').innerHTML=bar(which==='include'?'Добавить чаты':'Исключить чаты',true)
  search.value=''
  editor.inert=true
  editor.hidden=true
  picker.hidden=false
  listPicker()
  picker.querySelector('.feRound').focus({preventScroll:true})
  motion(picker,[{opacity:.55,transform:'translateX(32px)'},{opacity:1,transform:'none'}],240)
 }
 function closePicker(apply){
  if(apply)draft=pick
  pick=null
  picker.hidden=true
  editor.hidden=false
  editor.inert=false
  if(apply)render()
  motion(editor,[{opacity:.7,transform:'translateX(-22px)'},{opacity:1,transform:'none'}],240)
  find('[data-fe="'+section+'"]').focus({preventScroll:true})
 }
 function goBack(){
  if(!busy&&!signal.aborted){
   if(mode==='add')back()
   else if(pick)closePicker(false)
   else if(!glyphs.hidden)openEmoji(false)
   else back()
  }
  return true
 }
 async function commit(source){
  if(busy||signal.aborted)return
  const page=pick?picker:editor
  const tick=page.querySelector('.feDone')
  if(tick.disabled)return
  busy=true
  page.setAttribute('aria-busy','true')
  page.inert=true
  tick.disabled=true
  try{
   await save({...folder,name:name.value.trim(),types:[...source.types],include:[...source.include],exclude:[...source.exclude],color})
  }catch(e){
   if(signal.aborted)return
   page.inert=false
   tick.disabled=false
   page.removeAttribute('aria-busy')
   busy=false
   problem(e instanceof TypeError?'Нет связи. Повторите попытку.':e.message||'Не удалось сохранить папку.')
  }
 }
 function split(value){
  const at=value.indexOf(':')
  return at<0?[value,'']:[value.slice(0,at),value.slice(at+1)]
 }
 function toggle(set,id){if(set.has(id))set.delete(id);else set.add(id)}
 function toggleRoom(id){
  const row=byId.get(id)
  if(!row)return
  if(section==='exclude'){
   toggle(pick.exclude,id)
   if(pick.exclude.has(id))pick.include.delete(id)
  }else if(selected(row)){
   pick.include.delete(id)
   if(pick.types.has(row.type))pick.exclude.add(id)
  }else{
   pick.exclude.delete(id)
   if(!pick.types.has(row.type))pick.include.add(id)
  }
  refreshTicks()
 }
 container.addEventListener('click',e=>{
  const control=e.target.closest('[data-fe]')
  if(!control||busy)return
  e.stopPropagation()
  const [action,id]=split(control.dataset.fe)
  problem()
  haptic?.()
  switch(action){
   case 'back':goBack();break
   case 'save':commit(draft);break
   case 'apply':if(mode==='add')commit(pick);else closePicker(true);break
   case 'include':case 'exclude':showPicker(action);break
   case 'color':color=id;paintColor();break
   case 'emoji':openEmoji(glyphs.hidden);break
   case 'glyph':{
    name.setRangeText(emoji[Number(id)],name.selectionStart,name.selectionEnd,'end')
    openEmoji(false)
    name.focus({preventScroll:true})
    valid()
    break
   }
   case 'removeType':draft.types.delete(id);rows('include');break
   case 'remove':{const [which,rid]=split(id);draft[which].delete(rid);rows(which);break}
   case 'more':more[id]=!more[id];rows(id);break
   case 'type':toggle(pick.types,id);refreshTicks();break
   case 'room':toggleRoom(id);break
   case 'clear':search.value='';listPicker();search.focus();break
  }
 },{signal})
 container.addEventListener('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();goBack()}
  if(e.key==='Enter'&&!e.isComposing&&(e.target===name||e.target===search))e.target.blur()
 },{signal})
 name.addEventListener('input',()=>{problem();valid()},{signal})
 search.addEventListener('input',listPicker,{signal})
 render()
 if(mode==='add')showPicker('include')
 else editor.querySelector('.feRound').focus({preventScroll:true})
 return {back:goBack}
}


// Selection and undo belong to this particular inbox and authenticated actor.
// Keep the boundary of each conversation as it was when its row was selected.
function wireInboxTools({root,signal,btn,icon,esc,unreadCount,haptic,motion,reduced,rails,refreshList,act,confirm,
    setEditRooms,folder,title,cleared,announce,canChange,canPull}){
 const inbox=root.querySelector('.inbox'),rows=inbox.querySelector('.rows')
 const tools=inbox.querySelector('.roomTools'),undo=inbox.querySelector('.roomUndo')
 const picked=new Map()
 const item=r=>({room:r.id,before:r.messages.at(-1)?.id||0})
 const unread=r=>r.manualUnread||unreadCount(r)
 const on=(el,key,fn,opts={})=>el.addEventListener(key,fn,{...opts,signal})
 let visible=[],eligible=[],archived=false,editing=false,available=false,lastUndo,timer,confirmItems,pull,shown=false,collapsedEmpty=false,actor
 const read=tools.querySelector('[data-action=roomsRead]'),archive=tools.querySelector('[data-action=roomsArchive]'),remove=tools.querySelector('[data-action=roomsDelete]')
 function clearUndo(){
   clearTimeout(timer);lastUndo=null;undo.hidden=true
 }
 function reset(){
   clearUndo();picked.clear();confirmItems=null;pull=null;shown=false;collapsedEmpty=false
   ghost?.remove();ghost=null;inbox.style.zIndex=''
   rows.style.removeProperty('--pull')
   rows.classList.remove('hasArchive','pulling')
 }
 on(signal,'abort',reset)
 function update(user,editingNow,inArchive,list,hasArchive,availableRooms){
   if(actor!==user){reset();actor=user}
   visible=list;eligible=availableRooms;archived=inArchive;available=hasArchive
   if(!editingNow||editing!==editingNow){picked.clear();confirmItems=null}
   editing=editingNow
   if(lastUndo&&(editing||archived&&!lastUndo.restore))clearUndo()
   if(available&&visible.length)collapsedEmpty=false
   if(available&&!visible.length&&!collapsedEmpty)shown=true
   rows.classList.toggle('hasArchive',shown&&available)
   if(!available&&pull)settle(false)
   // Filters only change what is visible. Keep the original read boundary of each pick.
   if(picked.size){
     const ids=new Set(eligible.map(r=>r.id))
     for(const id of picked.keys())if(!ids.has(id))picked.delete(id)
   }
   const edit=inbox.querySelector('.editRooms')
   tools.classList.toggle('hasSelection',!!picked.size)
   if(picked.size)edit.dataset.count=String(picked.size)
   else delete edit.dataset.count
   if(!editing)return
   edit.setAttribute('aria-label',picked.size?'Готово · Выбрано чатов '+picked.size:'Готово')
   read.title=picked.size?'Прочитать':'Прочитать все'
   read.setAttribute('aria-label',read.title)
   read.disabled=picked.size?!eligible.some(r=>picked.has(r.id)&&unread(r)):!visible.some(unread)
   archive.textContent=archived?'Вернуть':'В архив'
   archive.setAttribute('aria-label',archive.textContent)
   archive.disabled=remove.disabled=!picked.size
 }
 function toggle(key){
   const r=visible.find(r=>r.id===key)
   if(!editing||!r)return
   if(picked.has(key))picked.delete(key)
   else if(picked.size>=200)return announce('Можно выбрать до 200 чатов')
   else picked.set(key,item(r))
   haptic();refreshList()
   const b=Array.from(rows.querySelectorAll('.chatRow')).find(n=>n.dataset.rid===key)
   if(!root.classList.contains('pointerInput'))b?.focus({preventScroll:true})
   if(picked.has(key))motion(b?.querySelector('.roomCheck'),[{opacity:.6},{opacity:1}],120)
 }
 function offerUndo(items,restore=false){
   clearUndo()
   lastUndo={items,restore}
   undo.querySelector('span').textContent=restore?'Возвращено · '+items.length:'В архиве · '+items.length
   undo.hidden=false
   motion(undo,[{opacity:0,transform:'translateY(12px)'},{opacity:1,transform:'none'}],205)
   timer=setTimeout(clearUndo,5500)
 }
 async function action(key){
   const undoing=key==='roomsUndo'
   if(undoing?!lastUndo:!editing)return
   const op=undoing?(lastUndo.restore?'archive':'restore'):key==='roomsRead'?'read':key==='roomsArchive'?(archived?'restore':'archive'):'hide'
   const items=undoing?lastUndo.items:key==='roomsDeleteConfirm'?confirmItems:
     op==='read'&&!picked.size?visible.filter(unread).map(item):[...picked.values()]
   if(!items?.length||!canChange(op,items))return
   if(items.length>200)return announce('За один раз можно выбрать до 200 чатов')
   if(key==='roomsDelete'){
     confirmItems=items
     confirm('Удалить чаты у себя?','roomsDeleteConfirm','Удалить','Выбрано чатов · '+items.length+'. История исчезнет только у вас. Вы останетесь в группах.')
     return
   }
   if(!await act('roomsAction',{action:op,items}))return
   cleared(op,items)
   setEditRooms(false)
   if(archived&&!eligible.length)folder(false)
   if(!undoing&&(op==='archive'||op==='restore')){
     if(op==='archive')hideArchive()
     offerUndo(items,op==='restore')
   }else clearUndo()
 }
 function archiveRow(hidden){
   const recent=hidden.slice().sort((a,b)=>(b.messages.at(-1)?.ts||0)-(a.messages.at(-1)?.ts||0))
   const names=recent.map(r=>esc(title(r))).join(', ')
   const count=recent.filter(unread).length
   const label='<span class="col"><strong>Архив</strong><span class="ell">'+names+'</span></span>'
   const open=btn('archiveList','Архив','<i>'+icon('BoxIn',26)+'</i>'+label+(count?'<b>'+count+'</b>':''),'archiveLine')
   const fold=btn('archiveHide','Скрыть архив',icon('ChevronUp',18),'archiveHide','title="Скрыть архив"')
   return '<div class="archiveSlot" data-key="@archive">'+open+fold+'</div>'
 }
 // Drag down at the top to reveal. Only a drag starting on the archive
 // itself folds it interactively, leaving normal list scrolling untouched.
 function reveal(){
   if(!available||!canPull()||shown)return
   collapsedEmpty=false;shown=true;rails.close();rows.classList.add('hasArchive');haptic()
 }
 function hideArchive(){
   shown=false;rows.classList.remove('hasArchive')
 }
 function dismiss(){
   if(!available||!shown)return
   if(rows.querySelector('.archiveSlot')?.contains(focusedNode())){
     rows.querySelector('.chatRow')?.focus({preventScroll:true})
   }
   collapsedEmpty=!visible.length;hideArchive();haptic()
 }
 function settle(commit){
   const closing=pull?.closing
   pull=null;rows.classList.remove('pulling')
   if(commit)closing?dismiss():reveal()
   rows.style.removeProperty('--pull')
 }
 function start(x,y,target){
   if(!available||!canPull()||rows.scrollTop>0)return
   if(shown&&!target.closest('.archiveSlot'))return
   pull={x,y,amount:0,closing:shown}
 }
 function drag(x,y){
   if(!pull)return
   const dy=(y-pull.y)*(pull.closing?-1:1)
   if(!pull.moving){
     if(Math.max(Math.abs(x-pull.x),Math.abs(dy))<6)return
     if(dy<=0||Math.abs(x-pull.x)>dy*.85||rows.scrollTop>0)return settle(false)
     rails.close();rows.classList.add('pulling');pull.moving=true
   }
   pull.amount=Math.max(0,dy)
   const fraction=Math.min(1,pull.amount/(pull.closing?76:90))
   rows.style.setProperty('--pull',String(pull.closing?1-fraction:fraction))
   return true
 }
 function finish(cancel=false){
   if(pull)settle(!cancel&&pull.amount>=(pull.closing?28:54))
 }
 on(rows,'touchstart',e=>{
   if(e.touches.length!==1)return finish(true)
   const t=e.touches[0];start(t.clientX,t.clientY,e.target)
 },{passive:true})
 on(rows,'touchmove',e=>{
   if(e.touches.length!==1)return finish(true)
   const t=e.touches[0]
   if(drag(t.clientX,t.clientY)&&e.cancelable)e.preventDefault()
 },{passive:false})
 on(rows,'touchend',()=>finish())
 on(rows,'touchcancel',()=>finish(true))
 on(rows,'pointerdown',e=>{if(e.pointerType==='mouse'&&!e.button)start(e.clientX,e.clientY,e.target)})
 on(window,'pointermove',e=>{if(e.pointerType==='mouse'&&e.buttons===1)drag(e.clientX,e.clientY)})
 on(window,'pointerup',e=>{if(e.pointerType==='mouse')finish()})
 on(window,'pointercancel',e=>{if(e.pointerType==='mouse')finish(true)})
 on(window,'blur',()=>finish(true))
 on(window,'resize',()=>finish(true))
 on(rows,'focusin',e=>{if(e.target.matches('.archiveLine'))reveal()})
 on(rows,'wheel',e=>{
   if(e.ctrlKey||e.shiftKey||rows.scrollTop>0||Math.abs(e.deltaY)<=Math.abs(e.deltaX)*1.5)return
   if(e.deltaY<0)reveal()
   else if(shown&&canPull()&&(e.target.closest('.archiveSlot')||rows.scrollHeight<=rows.clientHeight)){
     if(e.cancelable)e.preventDefault()
     dismiss()
   }
 },{passive:false})
 on(rows,'scroll',()=>{
   if(!available||!shown||pull)return
   const height=rows.querySelector('.archiveSlot')?.offsetHeight
   if(height&&rows.scrollTop>=height){
     const y=rows.scrollTop
     rows.classList.add('pulling')
     hideArchive()
     rows.scrollTop=y-height
     rows.classList.remove('pulling')
   }
 },{passive:true})
 // Preserve the outgoing page as a non-interactive visual layer while the
 // same live list switches data. Clip both pages to the original column.
 let ghost
 function transition(next,change){
   ghost?.remove()
   if(reduced()||!inbox.offsetWidth)return change()
   const old=inbox.cloneNode(true),before=rows.scrollTop
   const clip=ghost=document.createElement('div')
   clip.className='archiveClip';clip.style.width=inbox.offsetWidth+'px'
   clip.append(old)
   old.inert=true
   old.setAttribute('aria-hidden','true')
   for(const b of old.querySelectorAll('[data-action],[data-rid]')){
     b.removeAttribute('data-action');b.removeAttribute('data-rid')
   }
   old.classList.add('archiveGhost')
   inbox.after(clip)
   old.querySelector('.rows').scrollTop=before
   change()
   const off='translateX(100%)',behind='translateX(-16%)'
   const opts={easing:'cubic-bezier(.22,.74,.22,1)'}
   clip.style.zIndex=next?'0':'2'
   inbox.style.zIndex=next?'2':'0'
   const leaving=motion(old,[{transform:'none'},{transform:next?behind:off,opacity:next ? .72 : 1}],295,opts)
   motion(inbox,[{clipPath:next?'inset(0 0 0 100%)':'inset(0)',opacity:next?1:.72},{clipPath:'inset(0)',opacity:1}],295,opts)
   for(const el of inbox.children)motion(el,[{transform:next?off:behind},{transform:'none'}],295,opts)
   const done=()=>{clip.remove();if(ghost===clip){ghost=null;inbox.style.zIndex=''}}
   if(leaving)leaving.finished.then(done,done)
   else done()
 }
 return {update,toggle,action,archiveRow,archiveVisible:empty=>shown||(empty&&!collapsedEmpty),offerUndo,hideArchive,dismiss,transition,selected:key=>picked.has(key)}
}


// Both searches treat the query as plain text and highlight escaped message content.
function searchPattern(term){return new RegExp(term.replace(/[.*+?^\$\{\}()|[\]\\]/g,'\\$&'),'giu')}
function markSearchText(text,pattern,esc){
   if(!pattern)return esc(text)
   let html='',start=0
   for(const hit of text.matchAll(pattern)){
     html+=esc(text.slice(start,hit.index))+'<mark class="tsMark">'+esc(hit[0])+'</mark>'
     start=hit.index+hit[0].length
   }
   return html+esc(text.slice(start))
 }
function clearMessageMarks(node){
 for(const mark of node.querySelectorAll('mark.tsMark'))mark.replaceWith(mark.textContent)
 node.normalize()
 node.classList.remove('tsMarked')
}
// Match the complete message once, even when a phrase crosses a URL boundary.
// Split text nodes only, keeping each link and its navigation policy intact.
function markMessageText(node,pattern){
 const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT),parts=[]
 for(let part=walker.nextNode();part;part=walker.nextNode())parts.push(part)
 const hits=node.textContent.matchAll(pattern)
 let hit=hits.next().value,offset=0
 for(const part of parts){
   if(!hit)break
   const end=offset+part.length,frag=document.createDocumentFragment()
   let cursor=0
   while(hit&&hit.index<end){
     const from=Math.max(0,hit.index-offset),to=hit.index+hit[0].length
     const mark=document.createElement('mark')
     mark.className='tsMark'
     mark.textContent=part.data.slice(from,to-offset)
     frag.append(part.data.slice(cursor,from),mark)
     cursor=to-offset
     if(to>end)break
     hit=hits.next().value
   }
   if(cursor){frag.append(part.data.slice(cursor));part.replaceWith(frag)}
   offset=end
 }
}
function highlightMatch(bubble,m,pattern,esc){
   let first
   for(const [text,selector] of [[m.text,'.words'],[m.file?.transcript,'.transcript'],[m.file?.name,'button.file .ell']]){
     if(!text||text.search(pattern)<0)continue
     let node=bubble.querySelector(selector)
     if(!node){
       // A collapsed voice transcript or a photo's filename may be the only match.
       node=document.createElement('span')
       node.className='tsExtra'
       node.innerHTML=selector==='.transcript'?messageText(text,esc,false):esc(text)
       bubble.querySelector('time').before(node)
     }
     if(node.classList.contains('tsMarked'))clearMessageMarks(node)
     markMessageText(node,pattern)
     node.classList.add('tsMarked')
     first ||= node.querySelector('.tsMark')
   }
   return first
}
// The feed stays mounted. Older pages are searched separately until a jump loads them into the chat.
function wireThreadSearch({root,signal,service,icon,esc,ava,get,now,day,summary,room,messages,me,motion,reduced,fail,haptic,jump}){
 let session
 const active=()=>!!session
 const control=(key,label,html,cl='',attrs='')=>'<button type="button" class="cursor-interaction '+cl+'" data-ts="'+key+'" aria-label="'+esc(label)+'" '+attrs+'>'+html+'</button>'
 const calendar='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 21H5a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v3M7 2v4m8-4v4M2 9h18"/><circle cx="16" cy="16" r="4.25"/><path d="m19 19 3.2 3.2"/></svg>'
 const dateKey=ts=>{
   const d=new Date(ts)
   return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
 }
 const total=n=>n+' '+(n%100>=11&&n%100<=14?'сообщений':n%10===1?'сообщение':n%10>=2&&n%10<=4?'сообщения':'сообщений')
 const current=s=>session===s&&me()===s.actor&&room()?.id===s.rid&&!room().hidden&&s.feed.parentNode===s.main
 const version=(r,actor)=>JSON.stringify([r.historyRev,r.since?.[actor],r.members,r.messages[0]?.id])
 function unmark(s){
   for(const extra of s.feed.querySelectorAll('.tsExtra'))extra.remove()
   for(const node of s.feed.querySelectorAll('.tsMarked'))clearMessageMarks(node)
   s.feed.querySelector('.tsCurrent')?.classList.remove('tsCurrent')
 }
 function highlight(s){
   unmark(s)
   if(!s.pattern)return
   const byId=new Map(s.hits.map(({m})=>[String(m.id),m]))
   for(const line of s.feed.querySelectorAll('.line[data-mid]')){
     const m=byId.get(line.dataset.mid)
     if(!m)continue
     highlightMatch(line.querySelector('.bub'),m,s.pattern,esc)
   }
 }
 function row(s,{m,text}){
   const user=get(m.author),name=m.author===s.actor?'Вы':user.name
   const first=s.pattern?text.search(s.pattern):0
   const start=Math.max(0,first-16),end=first+Math.max(120,s.term.length)
   const snippet=(start?'…':'')+text.slice(start,end)+(end<text.length?'…':'')
   const when=day(m.ts),stamp=when==='Сегодня'?now(m.ts):when
   const body=ava(user,47)+'<span class="tsPreview"><span class="tsMeta"><b class="ell">'+esc(name)+'</b><time>'+esc(stamp)+'</time></span><span class="tsSnippet">'+markSearchText(snippet,s.pattern,esc)+'</span></span>'
   return control('hit',name+' · '+stamp+' · '+snippet,body,'tsHit','data-ts-mid="'+esc(m.id)+'"')
 }
 function listRows(s){
   if(!s.listing)return
   const before=s.results.scrollTop
   const end=Math.min(s.limit,s.hits.length)
   const html=s.hits.slice(0,end).map(hit=>row(s,hit)).join('')
   s.results.innerHTML=html+(end<s.hits.length?control('more','Показать ещё','Показать ещё','tsMore'):'')||
     '<div class="blank">'+icon('Search',31)+(s.loading?'Поиск…':s.error?'Не удалось загрузить историю':s.term||s.date?'Ничего не найдено':'Введите запрос или выберите дату')+'</div>'
   s.results.scrollTop=before
 }
 function controls(s){
   const n=s.hits.length,i=s.hits.findIndex(hit=>hit.m.id===s.mid)
   s.clear.hidden=!s.input.value
   s.dayClear.hidden=!s.date
   if(s.date)s.dayClear.querySelector('span').textContent=s.date.split('-').reverse().join('.')
   s.dayPicker.classList.toggle('tsFiltered',!!s.date)
   s.toggle.textContent=s.listing?'В чате':'Списком'
   s.toggle.setAttribute('aria-label',s.toggle.textContent)
   s.toggle.setAttribute('aria-pressed',String(s.listing))
   s.nav.hidden=s.listing||!n
   s.up.disabled=i<0||i===n-1
   s.down.disabled=i<=0
   s.count.textContent=s.listing?total(n):n?(i+1)+' из '+n:s.loading?'Поиск…':s.error?'':s.term||s.date?'Ничего не найдено':''
   s.count.hidden=!s.count.textContent
   s.retry.hidden=!s.error
   s.feed.querySelector('.tsCurrent')?.classList.remove('tsCurrent')
   if(s.mid!=null)s.feed.querySelector('[data-mid="'+s.mid+'"]')?.classList.add('tsCurrent')
 }
 async function locate(s){
   if(s.jumping||s.mid==null||s.listing)return
   const mid=s.mid
   s.jumping=true
   try{
     await jump(mid)
     if(!current(s)||s.listing||s.mid!==mid)return
     const item=s.feed.querySelector('.tsCurrent'),first=item?.querySelector('.tsMark')
     if(first&&item.offsetHeight>s.feed.clientHeight){
       const box=s.feed.getBoundingClientRect(),at=first.getBoundingClientRect()
       s.feed.scrollTo({top:s.feed.scrollTop+at.top-box.top-box.height*.35,behavior:reduced()?'instant':'smooth'})
     }
   }catch(e){if(current(s)&&mid===s.mid)fail(e)}
   finally{
     s.jumping=false
     if(current(s)&&s.mid!==mid)locate(s)
   }
 }
 function select(s,mid){
   s.mid=mid
   controls(s)
   locate(s)
 }
 function move(s,delta){
   const index=s.hits.findIndex(hit=>hit.m.id===s.mid)
   const next=s.hits[index+delta]
   if(next)select(s,next.m.id)
 }
 function listing(s,value,mid){
   s.listing=value
   s.main.classList.toggle('tsList',value)
   s.results.hidden=!value
   s.feed.inert=value
   if(value){
     listRows(s)
     controls(s)
     motion(s.results,[{opacity:.35},{opacity:1}],160)
   }else{
     s.results.replaceChildren()
     select(s,mid??s.mid)
     if(mid!=null)s.toggle.focus({preventScroll:true})
   }
 }
 function search(s,reset=false){
   const list=messages(room()),before=list[0]?.id
   const old=s.mid
   s.hits=[]
   if(s.term||s.date){
     const add=m=>{
       if(m.deleted||s.date&&dateKey(m.ts)!==s.date)return
       const parts=[m.text,m.file?.transcript,m.file?.name]
       const text=s.pattern?parts.find(t=>t&&t.search(s.pattern)>=0):summary(m)
       if(text||!s.pattern)s.hits.push({m,text:text||'Сообщение'})
     }
     for(let i=list.length-1;i>=0;i--)add(list[i])
     // A jump may already have prepended one or more of these pages to the live feed.
     for(const m of s.archive)if(m.id<before)add(m)
   }
   if(reset){
     s.limit=60
     s.results.scrollTop=0
     s.feed.querySelector('.line.blink')?.classList.remove('blink')
   }
   if(reset||!s.hits.some(hit=>hit.m.id===old))s.mid=s.hits[0]?.m.id
   highlight(s)
   listRows(s)
   controls(s)
   if(reset||s.mid!==old)locate(s)
 }
 async function older(s){
   const token=s.epoch
   const valid=()=>current(s)&&s.epoch===token&&version(room(),s.actor)===s.version
   try{
     while(valid()&&s.cursor){
       const before=s.cursor,rows=await service.history(s.rid,before)
       if(!valid())return
       const page=rows.filter(m=>m.id<before)
       s.cursor=page.length&&rows.length>=100?page[0].id:null
       for(let i=page.length-1;i>=0;i--)s.archive.push(page[i])
       if(!s.cursor)break
       if(s.archive.length%500===0)search(s)
       await new Promise(resolve=>setTimeout(resolve,35))
     }
   }catch(e){
     if(!valid())return
     if([401,403,404].includes(e.status)){close();fail(e);return}
     s.error=true
   }finally{
     if(valid()){s.loading=false;search(s)}
   }
 }
 function run(s,reset){
   const load=!s.loading&&!s.error&&s.cursor&&(s.term||s.date)
   if(load)s.loading=true
   search(s,reset)
   if(load)older(s)
 }
 function update(){
   const s=session
   if(!s)return
   if(!current(s)){close();return}
   const r=room(),key=version(r,s.actor)
   if(s.version===key&&s.first===s.feed.firstElementChild)return
   s.first=s.feed.firstElementChild
   if(s.version!==key){
     s.epoch++
     s.version=key
     s.archive=[]
     s.cursor=!service.demo&&service.history&&r.messages.length>=100?messages(r)[0]?.id:null
     s.error=s.loading=false
   }
   run(s,false)
 }
 function change(s){
   const term=s.input.value.trim(),date=s.dateInput.value
   s.clear.hidden=!s.input.value
   if(term===s.term&&date===s.date)return
   s.term=term
   s.date=date
   s.pattern=term?searchPattern(term):null
   if(!term&&!date){
     s.epoch++
     s.error=s.loading=false
     s.mid=undefined
     if(s.listing)listing(s,false)
   }
   run(s,true)
 }
 function click(s,e){
   const button=e.target.closest('[data-ts]')
   if(!button||!current(s))return
   e.stopPropagation()
   haptic()
   switch(button.dataset.ts){
     case 'close':close();break
     case 'clear':s.input.value='';change(s);s.input.focus({preventScroll:true});break
     case 'dayClear':s.dateInput.value='';change(s);s.toggle.focus({preventScroll:true});break
     case 'up':move(s,1);break
     case 'down':move(s,-1);break
     case 'list':listing(s,!s.listing);break
     case 'more':s.limit+=60;listRows(s);break
     case 'retry':s.error=false;run(s,false);break
     case 'hit':listing(s,false,+button.dataset.tsMid);break
   }
 }
 function open(){
   if(session){session.input.focus({preventScroll:true});return}
   const main=root.querySelector('main.room'),feed=main?.querySelector('.feed'),r=room()
   if(!feed||!r||r.hidden||signal.aborted)return
   const s=session={main,feed,rid:r.id,actor:me(),epoch:0,handlers:new AbortController(),term:'',date:'',limit:60,listing:false}
   const q=selector=>main.querySelector(selector)
   const attach=(name,html)=>{
     const el=document.createElement('div')
     el.className=name;el.innerHTML=html;main.append(el)
     return el
   }
   const placeholder='Поиск в этом чате'
   s.top=attach('tsTop','<div class="tsField glass">'+icon('Search',20)+'<input type="text" inputmode="search" enterkeyhint="search" maxlength="160" placeholder="'+placeholder+'" aria-label="'+placeholder+'" autocomplete="off" autocapitalize="off" spellcheck="false">'+control('clear','Очистить запрос',icon('X',13),'tsClear','hidden')+'</div>'+control('close','Закрыть поиск',icon('X',24),'glass tsCircle')+control('dayClear','Сбросить дату',calendar+'<span></span>'+icon('X',14),'tsDay glass','hidden'))
   s.top.setAttribute('role','search')
   s.results=attach('tsResults scroll','')
   s.results.hidden=true
   s.results.setAttribute('aria-label','Результаты поиска')
   s.results.setAttribute('role','region')
   const arrows=control('up','К более раннему сообщению',icon('ChevronUp',25),'glass tsCircle')+control('down','К более позднему сообщению',icon('ChevronDown',25),'glass tsCircle')
   s.bottom=attach('tsBottom','<div class="tsNav" hidden>'+arrows+'</div><div class="tsStats glass"><label class="tsCalendar cursor-interaction">'+calendar+'<input type="date" aria-label="Поиск по дате"></label><span class="tsCount" role="status" hidden></span></div>'+control('list','Списком','Списком','tsToggle glass')+control('retry','Повторить загрузку истории','Не удалось загрузить историю · Повторить','tsRetry glass','hidden'))
   Object.assign(s,{input:q('.tsField input'),clear:q('[data-ts=clear]'),dayPicker:q('.tsCalendar'),dayClear:q('.tsDay'),dateInput:q('.tsCalendar input'),count:q('.tsCount'),nav:q('.tsNav'),up:q('[data-ts=up]'),down:q('[data-ts=down]'),toggle:q('.tsToggle'),retry:q('.tsRetry')})
   const listen=(el,event,handler)=>el.addEventListener(event,handler,{signal:s.handlers.signal})
   listen(main,'click',e=>click(s,e))
   listen(s.input,'input',()=>change(s))
   listen(s.dateInput,'input',()=>change(s))
   listen(s.dateInput,'change',()=>change(s))
   listen(s.input,'keydown',e=>{
     if(e.isComposing||!['Enter','ArrowUp','ArrowDown'].includes(e.key))return
     e.preventDefault()
     if(s.listing)listing(s,false)
     else move(s,e.key==='ArrowDown'||e.shiftKey?-1:1)
   })
   const atBottom=feed.scrollHeight-feed.scrollTop-feed.clientHeight<12
   main.classList.add('tsActive')
   update()
   if(atBottom)feed.scrollTop=feed.scrollHeight
   s.input.focus({preventScroll:true})
   motion(s.top,[{transform:'translateY(-8px)',opacity:.45},{transform:'none',opacity:1}],190)
   motion(s.bottom,[{transform:'translateY(8px)',opacity:.4},{transform:'none',opacity:1}],190)
 }
 function close(){
   const s=session
   if(!s)return false
   session=null
   s.handlers.abort()
   unmark(s)
   s.feed.inert=false
   s.feed.querySelector('.line.blink')?.classList.remove('blink')
   s.main.classList.remove('tsActive','tsList')
   s.top.remove();s.results.remove();s.bottom.remove()
   return true
 }
 signal.addEventListener('abort',close,{once:true})
 return {open,close,active,update}
}

// Results belong to the authenticated inbox, independently of the selected folder.
// Each hit names both the room and the exact message. A room row still opens its latest messages.
function wireInboxSearch({service,signal,getData,get,esc,icon,btn,face,title,day,now,empty}){
 const panel=document.createElement('section')
 panel.className='gsResults'
 panel.setAttribute('aria-label','Найденные сообщения')
 let session,timer
 const current=s=>session===s&&!signal.aborted&&getData().me===s.actor
 const part=(m,pattern)=>[m.text,m.file?.transcript,m.file?.name].find(t=>t&&t.search(pattern)>=0)
 function row(s,m){
   const r=s.rooms.get(m.room),text=part(m,s.pattern)
   if(!r||!text||m.deleted||m.id<=(r.since?.[s.actor]||0))return ''
   const at=text.search(s.pattern),start=Math.max(0,at-13),end=at+Math.max(s.term.length,110)
   const snippet=(start?'…':'')+text.slice(start,end)+(end<text.length?'…':'')
   const author=m.author===s.actor?'Вы':r.type==='group'?get(m.author).name:''
   const from=author?'<span class="gsAuthor">'+esc(author)+'</span>':''
   const file=text!==m.text&&m.file?icon(m.file.voice?'Mic':'FileText',15):''
   const name=title(r),when=day(m.ts),stamp=when==='Сегодня'?now(m.ts):when
   const archived=r.archived&&!s.archived?icon('BoxIn',15):''
   const label=[name,r.archived?'В архиве':'',author,snippet,stamp].filter(Boolean).join(' · ')
   const body=face(r,48)+'<span class="col"><span class="row"><strong class="ell">'+esc(name)+'</strong>'+archived+'<time>'+esc(stamp)+'</time></span>'+
     '<span class="gsText">'+from+file+markSearchText(snippet,s.pattern,esc)+'</span></span>'
   return btn('found',label,body,'gsHit','data-room="'+esc(m.room)+'" data-hit="'+esc(m.id)+'"')
 }
 function render(s){
   const hits=s.hits.map(m=>row(s,m)).join('')
   const more=s.error?'Повторить поиск':s.next?'Показать ещё':''
   const scope=s.archived?'В архиве':'Во всех чатах'
   let html=hits?'<h2 class="gsTitle">Сообщения<span>'+scope+'</span></h2>'+hits:''
   if(s.loading)html+='<div class="gsStatus" role="status">Поиск сообщений…</div>'
   else if(s.error)html+='<div class="gsStatus" role="alert">Не удалось загрузить сообщения</div>'
   else if(!hits&&!s.named&&!more)html=empty('Ничего не найдено','Search')
   if(more&&!s.loading)html+=btn('moreHits',more,more,'gsMore')
   if(html!==s.html){panel.innerHTML=html;s.html=html}
 }
 // Compatibility with a host that only supplies the original, paged history adapter.
 async function local(s){
   const hits=[]
   for(const r of s.rooms.values()){
     let page=r.messages
     while(page.length){
       for(const m of page)if(!m.deleted&&part(m,s.pattern))hits.push({...m,room:r.id})
       if(service.demo||!service.history||page.length<100)break
       const before=page[0].id
       page=await service.history(r.id,before)
       if(!current(s)||page[0]?.id>=before)return []
     }
   }
   return hits.sort((a,b)=>b.ts-a.ts||b.id-a.id)
 }
 async function load(s){
   if(!current(s)||s.loading)return
   s.error=false;s.loading=true;render(s)
   try{
     if(!service.searchMessages){
       s.local ||= await local(s)
       if(!current(s))return
       s.hits=s.local.slice(0,s.hits.length+40)
       s.next=s.hits.length<s.local.length
     }else{
       const page=await service.searchMessages(s.term,s.next,s.archived)
       if(!current(s))return
       for(const m of page.hits){
         if(!s.rooms.has(m.room)||!Number.isSafeInteger(m.id)||s.seen.has(m.id))continue
         s.seen.add(m.id)
         s.hits.push(m)
       }
       s.next=page.next>0&&(!s.next||page.next<s.next)?page.next:null
     }
   }catch(e){
     if(!current(s))return
     s.error=true
     if(e.status===401||e.status===403){s.hits=[];s.seen.clear();s.next=null}
   }finally{
     if(current(s)){s.loading=false;render(s)}
   }
 }
 function reset(){
   clearTimeout(timer);session=null;panel.replaceChildren()
 }
 function update(term,archived,named){
   if(!term){if(session)reset();return}
   const data=getData()
   if(session?.data===data&&session.archived===archived&&session.term===term){
     if(named!==session.named){session.named=named;render(session)}
     return panel
   }
   const rooms=new Map(data.rooms.filter(r=>!r.hidden&&(!archived||r.archived)).map(r=>[r.id,r]))
   // Read receipts, typing and online status must not reset pagination or restart the search.
   const version=JSON.stringify([...rooms.values()].map(r=>[r.id,r.since?.[data.me],r.historyRev,
     r.messages.map(m=>[m.id,m.deleted,m.text,m.file?.name,m.file?.transcript])]))
   if(session&&session.term===term&&session.archived===archived&&session.version===version&&current(session)){
     Object.assign(session,{data,rooms,named})
     render(session)
     return panel
   }
   reset()
   const s=session={term,pattern:searchPattern(term),actor:data.me,archived,named,rooms,data,version,hits:[],seen:new Set(),next:null}
   if(service.demo)load(s)
   else{
     s.loading=true;render(s)
     timer=setTimeout(()=>{s.loading=false;load(s)},180)
   }
   return panel
 }
 signal.addEventListener('abort',reset,{once:true})
 return {update,more(){if(session)load(session)},selected(node){
   const s=session
   if(!s||!current(s)||!panel.contains(node))return
   const hit=s.hits.find(m=>m.room===node.dataset.room&&m.id===+node.dataset.hit)
   if(hit)return {hit,pattern:s.pattern,valid:()=>current(s)}
 }}
}

// Adapted from AMBAR Calls. Keep the journal mounted and never open a thread here.
function wireCallProfile({root,signal,host,getData,ava,icon,esc,day,now,role,duration,motion,reduced,haptic,canCall,dial,select,onReturn}){
 const base=root.querySelector('.layout'),detail=base.querySelector('.hubDetail')
 let current
 const person=id=>getData()?.users.find(u=>u.id===id)
 const control=(key,label,glyph)=>'<button type="button" class="cursor-interaction" data-cp="'+key+'" aria-label="'+esc(label)+'">'+glyph+'</button>'
 const zap='<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" aria-hidden="true"><path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/></svg>'
 const missed='<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round"><path d="M21 5 12 14 3 5M3 12V5h7"/></svg>'
 function historyFor(id){
   const log=(host.getCalls?.()||[]).filter(r=>r.user===id&&Number.isFinite(r.ts)).sort((a,b)=>b.ts-a.ts)
   if(!log.length)return '<p>С этим контактом ещё не было звонков</p>'
   return '<ol>'+log.map(r=>{
     const video=r.kind==='video',out=r.direction==='out',lost=r.result==='missed'
     const label=({missed:'Пропущенный',cancelled:'Вызов отменён',declined:'Отклонён',answered:out?'Исходящий':'Входящий'})[r.result]||'Вызов'
     const glyph=lost?missed:icon(video?'CallCamera':out?'ArrowOut':'ArrowIn',19)
     const details=[day(r.ts),video?'Видео':'',r.result==='answered'&&r.duration>0?duration(Math.floor(r.duration)):''].filter(Boolean).join(' · ')
     return '<li'+(lost||r.result==='declined'?' class="cpLost"':'')+'>'+glyph+'<span><b>'+esc(label)+'</b><small>'+esc(details)+'</small></span><time>'+esc(now(r.ts))+'</time></li>'
   }).join('')+'</ol>'
 }
 function update(){
   const s=current
   if(!s)return
   const user=person(s.id),self=person(s.actor)
   if(!user||!self||s.actor!==getData().me){release();return}
   if(s.closing)return
   const {$,button,id}=s
   const portrait=ava(user,120)
   if(s.photo!==portrait){
     $('.cpPortrait').innerHTML=portrait
     s.photo=portrait
   }
   $('.cpName').textContent=user.name
   $('.cpRole').textContent=[role(user),user.district].filter(Boolean).join(' · ')
   $('.cpPresence').textContent=user.online?'В сети':'Не в сети'
   $('.cpPresence').classList.toggle('cpOnline',!!user.online)
   const roleIcon=({owner:'Crown',op:'Headset',driver:'CarFront',star:'Star'})[user.role]
   $('.cpBadge').hidden=!roleIcon
   if(roleIcon&&s.roleIcon!==roleIcon)$('.cpBadge').innerHTML=icon(roleIcon,19)
   s.roleIcon=roleIcon
   const live=!!host.isCallActive?.()
   for(const kind of ['audio','video']){
     button(kind).hidden=live||!canCall(id,kind)
     button(kind).setAttribute('aria-label',(kind==='audio'?'Позвонить':'Видео')+' · '+user.name)
   }
   button('resume').hidden=!live||!host.resumeCall
   const favorite=button('favorite'),quick=button('quick')
   favorite.hidden=!(isBoss(self.role)&&!user.aside&&host.getFavorites&&host.setFavorite)
   if(!favorite.hidden){
     const saved=host.getFavorites()?.includes(id)||false
     favorite.setAttribute('aria-pressed',String(saved))
     favorite.setAttribute('aria-label',saved?'Убрать из избранного':'В избранное')
   }
   quick.hidden=!(isBoss(self.role)&&!user.aside&&host.getQuickCall&&host.setQuickCall)
   if(!quick.hidden){
     quick.setAttribute('aria-checked',String(host.getQuickCall()===id))
     quick.setAttribute('aria-label','Быстрый вызов · '+user.name)
   }
   const history=historyFor(id)
   if(s.history!==history){
     $('.cpHistory').innerHTML=history
     s.history=history
   }
 }
 async function act(s,key){
   if(current!==s||s.closing)return
   if(key==='back')return back()
   if(s.pending||s.button(key).hidden||getData()?.me!==s.actor||!person(s.id))return
   s.pending=true
   try{
     if(key==='resume')return await host.resumeCall?.()
     if(key==='audio'||key==='video'){
       if(canCall(s.id,key)&&!host.isCallActive?.())await dial(s.id,key)
       return
     }
     if(!isBoss(person(s.actor)?.role))return
     if(key==='favorite')await host.setFavorite(s.id,!host.getFavorites().includes(s.id))
     else if(key==='quick')await host.setQuickCall(host.getQuickCall()===s.id?null:s.id)
     if(current!==s||s.closing)return
     update()
     haptic()
     motion(s.button(key).querySelector('svg'),[{transform:'scale(.7)'},{transform:'scale(1.13)',offset:.64},{transform:'none'}],230)
   }catch{
     if(s!==current||s.closing)return
     const note=s.$('.cpNotice')
     note.textContent=key==='quick'||key==='favorite'?'Не удалось сохранить изменение':'Звонок сейчас недоступен'
     note.hidden=false
     clearTimeout(s.timer)
     s.timer=setTimeout(()=>note.hidden=true,2500)
   }finally{s.pending=false}
 }
 function release(){
   const s=current
   if(!s)return
   current=null
   clearTimeout(s.timer)
   s.slide?.cancel()
   s.el.remove()
   select(null)
 }
 function back(){
   const s=current
   if(!s)return false
   if(s.closing)return true
   s.closing=true
   const start=getComputedStyle(s.el).transform
   s.slide?.cancel()
   s.el.inert=true
   const done=()=>{
     if(current!==s)return
     release()
     if(s.origin?.isConnected&&!s.origin.closest('[inert]'))s.origin.focus({preventScroll:true})
     onReturn()
   }
   s.slide=motion(s.el,[{transform:start},{transform:'translateX(101%)'}],265)
   if(s.slide)s.slide.finished.then(done,done)
   else done()
   return true
 }
 function edge(s){
   const el=s.el
   let drag
   el.onpointerdown=e=>{
     if(e.isPrimary&&e.button===0&&!e.target.closest('button')&&e.clientX-el.getBoundingClientRect().left<30){
       drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:performance.now()}
     }
   }
   el.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId||s.closing)return
     const dx=e.clientX-drag.x,dy=Math.abs(e.clientY-drag.y)
     if(!drag.moved){
       if(dy>7&&dy>dx){drag=null;return}
       if(dx<8)return
       drag.moved=true
       s.slide?.cancel()
       el.setPointerCapture(e.pointerId)
     }
     if(!reduced())el.style.transform='translateX('+Math.max(0,dx)+'px)'
   }
   el.onpointerup=el.onpointercancel=el.onlostpointercapture=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const {x,y,start,moved}=drag;drag=null
     if(!moved||s.closing)return
     const dx=e.clientX-x
     if(e.type==='pointerup'&&dx>Math.abs(e.clientY-y)*1.25&&(dx>el.clientWidth*.3||dx>54&&performance.now()-start<280)){
       back();return
     }
     s.slide=motion(el,[{transform:el.style.transform||'none'},{transform:'none'}],190)
     el.style.transform=''
   }
 }
 function open(id,origin=focusedNode()){
   const actor=getData()?.me
   if(signal.aborted||base.inert||!actor||id===actor||!person(id))return
   const replacing=!!current
   if(replacing){
     if(!detail.clientWidth)return
     if(current.id===id&&!current.closing){
       current.origin=origin
       select(id,origin,current.el)
       current.el.scrollTo({top:0,behavior:reduced()?'instant':'smooth'})
       current.el.focus({preventScroll:true})
       return
     }
     release()
   }
   const el=document.createElement('section'),$=selector=>el.querySelector(selector)
   const s=current={el,$,id,actor,origin,button:key=>$('[data-cp="'+key+'"]')}
   el.className='callProfile scroll'
   el.setAttribute('aria-label','Профиль в звонках')
   el.tabIndex=-1
   el.innerHTML=`<div class="cpBody">
     <header class="cpTop">
       ${control('back','Назад к звонкам',icon('ChevronLeft',25)+'<span>Звонки</span>')}
       <span class="cpBadge" aria-hidden="true"></span>
       ${control('favorite','В избранное',icon('Star',21))}
     </header>
     <section class="cpHero">
       <div class="cpScene">
         <div class="cpPortrait"></div>
         <div class="cpWords">
           <h2 class="cpName"></h2>
           <p><span class="cpRole"></span><span class="cpPresence"></span></p>
         </div>
         <div class="cpButtons">
           ${control('video','Видео',icon('CallCamera',24)+'<span>Видео</span>')}
           ${control('audio','Позвонить',icon('CallHandset',24)+'<span>Позвонить</span>')}
           ${control('resume','Вернуться к звонку',icon('CallHandset',24)+'<span>Вернуться к звонку</span>')}
         </div>
       </div>
       ${control('quick','Быстрый вызов',zap+'Быстрый вызов<i aria-hidden="true"></i>')}
     </section>
     <section class="cpTimeline"><h3>История звонков</h3><div class="cpHistory"></div></section>
   </div><div class="cpNotice" role="status" hidden></div>`
   s.button('quick').setAttribute('role','switch')
   el.onclick=e=>{
     e.stopPropagation()
     const node=e.target.closest('[data-cp]')
     if(node)act(s,node.dataset.cp)
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();back()}}
   edge(s)
   root.append(el)
   select(id,origin,el)
   update()
   el.focus({preventScroll:true})
   if(!replacing)s.slide=motion(el,[{transform:'translateX(100%)'},{transform:'none'}],310,{easing:'cubic-bezier(.22,.74,.19,1)'})
 }
 signal.addEventListener('abort',release,{once:true})
 return {open,active:()=>!!current,back,release,update}
}

function mountTeam(root,service,host={}){
 const $=(s,el=root)=>el.querySelector(s), $$=(s,el=root)=>Array.from(el.querySelectorAll(s))
 const esc=x=>String(x??'').replace(/[<>"'&]/g,k=>({'<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','&':'&amp;'}[k]))
 const svg=(name,size=21)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]||''}</svg>`
 const icon=(name,size=21)=>name==='Copy'
   ?'<i class="copyGlyph" aria-hidden="true">'+svg(name,size)+svg('Check',size)+'</i>'
   :svg(name,size)
 const btn=(act,label,content,cl='',attrs='')=>`<button class="cursor-interaction ${cl}" type="button" aria-label="${esc(label)}" data-action="${esc(act)}" ${attrs}>${content}</button>`
 const ib=(act,label,name,cl='',size=21)=>btn(act,label,icon(name,size),'ic '+cl)
 const empty=(text,ic='MessagesSquare')=>`<div class="blank">${icon(ic,30)}<span>${esc(text)}</span></div>`
 const names={op:'Оператор',driver:'Водитель',owner:'Владелец',star:'Старший'}
 const haptic=()=>{try{host.haptic?.()}catch{}}
 const role=u=>u?.label||names[u?.role]||'Сотрудник'
 const ell=t=>`<span class="ell">${esc(t)}</span>`
 const uid=()=>globalThis.crypto?.randomUUID?.()||String(Date.now())+'-'+Math.random().toString(36).slice(2)
 const now=d=>new Date(d).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'})
 const day=d=>{const t=new Date(d),z=new Date();if(t.toDateString()===z.toDateString())return 'Сегодня';z.setDate(z.getDate()-1);return t.toDateString()===z.toDateString()?'Вчера':t.toLocaleDateString('ru-RU',{day:'numeric',month:'short'})}
 const duration=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')
 const bytes=t=>t>=1048576?(t/1048576).toFixed(1)+' МБ':Math.ceil(t/1024)+' КБ'
 const match=(s,q)=>String(s||'').toLocaleLowerCase().includes(q.trim().toLocaleLowerCase())
 const blobUrls=new Map(),storage=new Map(),history=new Map(),limit=new Set(),openTexts=new Set()
 let db,me,id=null,playGeneration=0,sceneGeneration=0,filter='',lastScreen=null,reply=null,editing=null,rec=null,modal='',selected=new Set(),gname='',query='',busy=false,sending=false,track=null,sequence=0,notimer,oldFeed='',destroyed=false,serial=0,reloadTimer,menuId=null, nonce='',fileDraft=null,loaded=false,rate=1
 const get=u=>db.users.find(t=>t.id===u)||{id:u,name:'Сотрудник'}
 const room=()=>db?.rooms.find(r=>r.id===id)
 const inviteOnly=u=>u?.inviteOnly||u?.role==='owner'
 const peer=r=>get(r.members.find(u=>u!==me))
 const title=r=>r.type==='group'?r.name:peer(r).name
 const group=r=>r?.type==='group'
 const messages=r=>[...(history.get(r.id)||[]),...r.messages]
 const msg=k=>room()&&messages(room()).find(m=>m.id===+k)
 // Keep deletion records for pagination and read boundaries, never for presentation.
 const latest=r=>r.messages.findLast(m=>!m.deleted)||history.get(r.id)?.findLast(m=>!m.deleted)
 const sub=r=>group(r)?members(r.members.length):role(peer(r))
 const members=n=>n+' '+(n%100>=11&&n%100<=14?'участников':n%10===1?'участник':n%10>=2&&n%10<=4?'участника':'участников')
 const tick=(r,m)=>!m||m.author!==me?'':icon(r.members.some(u=>u!==me&&Number(r.since?.[u]||0)<m.id&&Number(r.read?.[u])>=m.id)?'CheckCheck':'Check',16)
 const type=f=>!f?'':f.voice?'voice':f.mime?.startsWith('image/')?'image':f.mime?.startsWith('video/')?'video':f.mime?.startsWith('audio/')?'audio':'file'
 const summary=m=>!m?'Начните переписку':m.deleted?'':m.text||({voice:'Голосовое · '+duration(Math.round(m.file?.duration||0)),image:'Фото',video:m.file?.round?'Видеосообщение · '+duration(Math.ceil(m.file.duration)):'Видео',audio:'Аудио',file:m.file?.name})[type(m.file)]||''
 function ava(u,size=45){
   if(isProfilePicture(u.contact?.picture))return `<span class="ava tone3" style="--av:${size}px" aria-hidden="true"><img alt="" src="${esc(u.contact.picture)}"></span>`
   const pic=service.demo||service.testPhotos?u.photo:null
   const source=host.avatarURL?.(u.id)
   if(source){
     try{
       const url=new URL(source,document.baseURI)
       if(url.protocol==='https:'||url.protocol==='blob:')return `<span class="ava tone3" style="--av:${size}px" aria-hidden="true">${esc(Array.from(u.name||'?')[0])}<img alt="" decoding="async" referrerpolicy="no-referrer" src="${esc(url.href)}"></span>`
     }catch{}
   }
   const c=String(u.id).codePointAt(String(u.id).length-1)%5
   const photo=Number.isInteger(pic)&&pic>=0?`background-image:var(--people);background-position:${pic%3*50}% ${Math.floor(pic/3)*50}%`:''
   return `<span class="ava tone${c}" style="--av:${size}px;${photo}" aria-hidden="true">${photo?'':esc(Array.from(u.name||'?')[0])}</span>`
 }
 function face(r,size=46){
   if(!group(r))return ava(peer(r),size).replace('class="ava ',peer(r).online?'class="ava online ':'class="ava ')
   if(isProfilePicture(r.picture))return `<span class="ava ga tone3" style="--av:${size}px" aria-hidden="true"><img alt="" src="${esc(r.picture)}"></span>`
   const tone=Array.from(r.name).reduce((n,c)=>(n*31+c.codePointAt(0))%5,0)
   const parts=r.name.match(/[\p{L}\p{M}\p{N}]+/gu)
   let initials=parts?.slice(0,2).map(s=>Array.from(s.toLocaleUpperCase())[0]).join('')
   if(!initials)initials=globalThis.Intl?.Segmenter?new Intl.Segmenter('ru').segment(r.name.trim()).containing(0)?.segment||'•':'•'
   return `<span class="ava ga tone${tone}" aria-hidden="true" style="--av:${size}px">${esc(initials)}</span>`
 }
 function announce(text){
   if(destroyed)return
   const el=$('.note');if(!el)return;el.textContent=text;el.hidden=false;clearTimeout(notimer);notimer=setTimeout(()=>el.hidden=true,3200)
 }
 function fail(e){announce(e.status===401?'Закройте приложение и откройте заново':e.name==='AbortError'||e instanceof TypeError?'Нет связи. Повторите попытку.':e.message||'Ошибка. Попробуйте ещё раз.')}
 let playback,hub,profile,groupProfile,callProfile,inboxSearch,inboxTools,editRooms=false,leaving=null,archived=false,folders,hideIntent=null
 // Only a hosting application knows the route that opened the messenger.
 const exitButton=typeof host.leaveSection==='function'
   ?btn('leaveSection','Вернуться в AMBAR',icon('ChevronLeft',23),'ic glass exitTeam','title="Вернуться в AMBAR"'):''
 let returning=false
 async function exitTeam(){
   if(returning||destroyed||!exitButton)return
   if(rec?.active()||fileDraft||editing)return announce('Сначала завершите запись или редактирование сообщения')
   if(editRooms)setEditRooms(false)
   returning=true
   try{
     haptic();presence.idle();stopTrack();profile.pause()
     await host.leaveSection()
   }finally{returning=false}
 }
 function shell(){
  root.innerHTML=`<div class="layout" data-view="calls"><aside class="inbox">
    <div class="ibhead">${ib("archiveBack","Все чаты","ChevronLeft","glass archiveBack")}<div class="inboxStart">${exitButton}${btn('editRooms','Править','<span>Править</span>','editRooms glass','aria-pressed="false"')}</div><h1><span class="inboxTitle">Чаты</span></h1>${ib('archiveMore','Действия с архивом','Ellipsis','glass archiveMore')}${ib('new','Новый чат','SquarePen','newChat',21)}</div>
    <div class="find" role="search">${icon('Search',18)}<input type="search" aria-label="Поиск чатов и сообщений" placeholder="Поиск" maxlength="160" autocomplete="off" enterkeyhint="search" spellcheck="false">${btn('clearFind','Очистить поиск',icon('X',16),'clearFind','hidden')}</div>
    <div class="chatKinds" role="group" aria-label="Папки чатов" hidden><div class="folderScroll"><i class="fdLens"></i></div><button class="folderNew cursor-interaction" aria-label="Настроить папки" type="button">${icon('FolderNew',20)}</button></div>
    <div class="invShelf" hidden></div>
    <div class="scroll rows"></div>
    <div class="roomTools glass" role="group" aria-label="Действия с чатами" hidden>${btn('roomsRead','Прочитать все',icon('CheckCheck',23)+'<span>Прочитать</span>')}${btn('roomsArchive','В архив','В архив')}${btn('roomsDelete','Удалить','Удалить')}</div>
    <div class="roomUndo" role="status" hidden>${icon('BoxIn',20)}<span></span>${btn('roomsUndo','Отменить','Отменить')}</div></aside>
    <main class="room"></main>
    <section class="hubPane"></section>
    <div class="hubDetail"></div>
    <div class="hubDock">
      <nav class="hubTabs glass" aria-label="Разделы"></nav>
      <button type="button" class="accountDock cursor-interaction glass" data-action="myAccount" aria-label="Мой профиль" hidden></button>
    </div>
    <div class="overlay" hidden></div><div class="note" role="status" hidden></div></div>`
  playback=wirePlayback({root,gap,bottom,signal:events.signal,service,get,duration,haptic,announce,
    groupName(rid){
      const r=db.rooms.find(x=>x.id===rid)
      return group(r)?r.name:''
    },
    canPlay(rid,m){
      if(destroyed||root.inert||document.hidden||rec?.active()||host.isCallActive?.())return false
      if(!m)return true
      const r=db.rooms.find(x=>x.id===rid)
      if(!r||r.hidden||m.id<=Number(r.since?.[me]||0))return false
      const latest=messages(r).find(x=>x.id===m.id)
      return latest?!latest.deleted&&latest.file?.id===m.file.id:m.id<r.messages[0]?.id
    },
    queue(rid){
      const r=db.rooms.find(x=>x.id===rid)
      return r?messages(r).filter(m=>!m.deleted&&type(m.file)==='audio'):[]
    },
    jump(rid,mid){
      if(busy||sending||destroyed||leaving||rec?.active()||fileDraft||editing)return
      if(!db.rooms.some(r=>r.id===rid&&!r.hidden))return stopTrack()
      closeOverlay();folders.close();themes.close();callProfile.release();profile.release()
      threadSearch.close()
      if(id!==rid||hub.page()!=='chats')showRoom(rid)
      if(id===rid)route('jump',String(mid)).catch(fail)
    },
    finished(prev){
      if(playingRound&&$('video',playingRound)===prev.media)resetRound()
      if(track?.audio===prev.media)updatePlay()
    }
  })
  playback.listen(item=>{
    track=item?.file.voice?{room:item.room,id:item.id,audio:item.media}:null
    if(track){rate=track.audio.playbackRate;updatePlay()}
    if(playingRound?.isConnected)updateRound(playingRound)
  })
  inboxSearch=wireInboxSearch({service,signal:events.signal,getData:()=>db,get,esc,icon,btn,face,title,day,now,empty})
  const find=$('.inbox .find input')
  $('.inbox .find').onclick=e=>{if(!e.target.closest('button'))find.focus()}
  find.oninput=()=>{if(db)setFilter(find.value)}
  find.onkeydown=e=>{
    if(e.isComposing)return
    if(e.key==='Enter')find.blur()
    if(e.key==='Escape'&&find.value){e.preventDefault();e.stopPropagation();setFilter('')}
  }
  inboxTools=wireInboxTools({root,signal:events.signal,btn,icon,esc,unreadCount,haptic,motion,reduced,rails,refreshList,act,confirm,
    setEditRooms,folder,title,announce,
    canPull:()=>!editRooms&&!archived&&!busy&&!modal&&!sending&&!leaving,
    canChange(op,items){
      if(op!=='read'&&items.some(i=>i.room===id)&&(rec?.active()||editing||fileDraft)){
        announce('Сначала завершите запись или отправку сообщения')
        return false
      }
      return true
    },
    cleared(op,items){
      if(op!=='read'&&items.some(i=>i.room===id))showRoom(null)
      if(op==='hide')for(const i of items)storage.delete(i.room)
    }
  })
  folders=wireChatFolders({root,copyText,bar:$('.chatKinds'),signal:events.signal,icon,esc,uid,title,face,ava,peer,match,
    openSent(rid){if(!rec?.active()&&!fileDraft&&!editing)showRoom(rid)},unreadCount,haptic,motion,reduced,allowExternal:externalSharing,
    getData:()=>db,refreshList,refresh,service,rails,announce,
    canPage:()=>!filter&&!archived&&hub.page()==='chats',
    previewPage,
    disabled:()=>busy||sending||leaving||rec?.active()||!db||destroyed||modal||themes.active()})
  const dial=(uid,kind)=>route('dial',uid,kind)
  hub=wireHub({root,host,exitButton,profile:uid=>openCallProfile(uid),dial,$,$$,btn,ib,ava,icon,esc,day,now,role,lastSeen,duration,match,empty,motion,getData:()=>db,signal:events.signal,showRoom,closeOverlay,haptic,announce})
  callProfile=wireCallProfile({root,host,signal:events.signal,getData:()=>db,ava,icon,esc,day,now,role,duration,motion,reduced,haptic,
    canCall:hub.enabled,dial,select:hub.selectContact,onReturn(){hub.render();host.onChange?.({page:hub.page(),role:get(me).role})}
  })
  profile=wirePerson({root,copyText,service,host,getData:()=>db,icon,esc,btn,ava,role,lastSeen,summary,type,day,now,bytes,duration,motion,signal:events.signal,
    playback,announce,haptic,fail,allowExternal:externalSharing,canCall:hub.enabled,select:hub.selectContact,
    dial,saveContact:(user,patch)=>act('editContact',{user,...patch}),
    async openThread(user,rid,mid){
      if(!rid||db.rooms.find(r=>r.id===rid)?.hidden)await act('direct',{user},'go')
      else if(id!==rid)showRoom(rid)
      if(mid&&id===rid)await route('jump',String(mid))
      if(!destroyed)host.onChange?.({page:'dialog',role:get(me).role})
    },
    searchThread(r,user,leaveProfile){
      if(!r||r.id!==id&&(fileDraft||editing||rec?.active()))return
      if(id!==r.id)showRoom(r.id)
      leaveProfile()
      if(id===r.id&&!destroyed)threadSearch.open()
    },
    themePicker(r,user,leaveProfile){
      if(r&&id!==r.id)showRoom(r.id)
      return themes.open({r,user,leaveProfile,exists:key=>db.rooms.some(t=>t.id===key&&!t.hidden)})
    },
    async clearThread(rid,before){
      const same=id===rid,actor=me,draft=same&&!editing?$('.entry')?.value:storage.get(rid)?.text
      const pending=same?fileDraft:null
      await act('clearHistory',{room:rid,before})
      if(destroyed||actor!==me)return
      const next=db.rooms.find(r=>r.id===rid)
      if(!next||!(next.since?.[me]>=before))throw Error('Не удалось очистить историю')
      if(draft)storage.set(rid,{text:draft,reply:null})
      if(same&&rid===id){
        $('.entry').value=draft||'';fileDraft=pending
        editing=null;reply=null;nonce='';renderRef();fit()
      }
      refreshList()
    },
    onReturn(){if(!destroyed){readLast();host.onChange?.({page:id?'dialog':hub.page(),role:get(me).role})}}
  })
  groupProfile=wireGroupProfile({root,signal:events.signal,room,getData:()=>db,get,esc,icon,btn,ava,face,
    role,lastSeen,members,service,summary,day,now,motion,haptic,fail,closeEditor:closeOverlay,
    onReturn(){if(!destroyed&&room()){readLast();host.onChange?.({page:'dialog',role:get(me).role})}}
  })
  hub.showTab(host.startTab||'calls',false)
 }
 function openCallProfile(uid,origin){
   if(busy||sending||destroyed||leaving||!db||profile.active()||hub.page()!=='calls'&&!get(uid).device)return
   if(!db.users.some(u=>u.id===uid&&u.id!==me))return
   if(modal)closeOverlay()
   if(host.openCallProfile)return host.openCallProfile(uid)
   callProfile.open(uid,origin)
 }
 function openPerson(uid,fromThread=false,origin){
   if(!fromThread&&(hub.page()==='calls'||get(uid).device))return openCallProfile(uid,origin)
   if(busy||sending||destroyed||leaving||rec?.active()||!db)return
   if(profile.active()&&(hub.page()!=='contacts'||!$('.hubDetail').clientWidth))return
   if(modal)closeOverlay()
   const current=room()
   const inSameChat=current&&!group(current)&&peer(current)?.id===uid&&hub.page()==='chats'
   presence.idle();closeAttach();profile.open(uid,fromThread||!!inSameChat,origin)
 }
 function setFilter(value,render=true){
   rails.close()
   const input=$('.inbox .find input')
   if(input.value!==value)input.value=value
   $('.inbox .clearFind').hidden=!value
   filter=value.trim()
   if(render){refreshList();$('.rows').scrollTop=0}
 }
 function setEditRooms(value){
   rails.close()
   openingHit=null
   editRooms=value
   const el=$('.editRooms')
   el.setAttribute('aria-pressed',String(value))
   el.setAttribute('aria-label',value?'Готово':'Править')
   $('span',el).textContent=value?'Готово':'Править'
   $('.inbox').classList.toggle('editingRooms',value)
   $('.roomTools').hidden=!value
   $('.layout').classList.toggle('archiveOpen',archived)
   if(db)refreshList()
 }
 function folder(next){
   rails.close()
   const change=()=>{
     archived=next;setFilter('',false)
     $('.inbox').classList.toggle('archived',next)
     $('.inboxTitle').textContent=next?'Архив':'Чаты'
     setEditRooms(false);$('.rows').scrollTop=0
   }
   if(next===archived)change()
   else inboxTools.transition(next,change)
 }
 const unreadCount=r=>r.unread??r.messages.filter(x=>x.author!==me&&!x.deleted&&x.id>(r.read?.[me]||0)).length
 const badgeCount=r=>!r||r.archived||r.muted||r.hidden?0:Math.max(r.manualUnread?1:0,unreadCount(r))
 // Keep each folder's rows and scroll offset independent. Detached pages are
 // never interactive or searchable and are reconciled on the next visit.
 const folderPages=new Map()
 let activePage
 function resetPages(){
   folderPages.clear();activePage=null;lastScreen=null
 }
 function pageKey(view){return (view.onlyUnread?'unread:':'folder:')+view.id}
 function previewPage(view){
   const hidden=db.rooms.filter(r=>r.archived&&!r.hidden)
   const hasArchive=view.id==='all'&&!view.onlyUnread&&!!hidden.length&&inboxTools.archiveVisible(!view.list.length)
   const html=listContent(view,hasArchive?hidden:[],[],Infinity)||empty('В папке пока нет чатов','MessageCircle')
   return {html,top:folderPages.get(pageKey(view))?.top||0,hasArchive}
 }
 function activatePage(view){
   const key=filter?'search':archived?'archive':pageKey(view)
   if(activePage?.key===key)return
   const rows=$('.rows')
   if(activePage?.cache){
     const fragment=document.createDocumentFragment(),top=rows.scrollTop
     while(rows.firstChild)fragment.append(rows.firstChild)
     folderPages.set(activePage.key,{id:activePage.id,fragment,top,html:lastScreen})
   }
   const page=folderPages.get(key)
   folderPages.delete(key)
   if(page)rows.replaceChildren(page.fragment)
   else rows.replaceChildren()
   activePage={key,id:view.id,cache:!filter&&!archived}
   lastScreen=page?.html??null
   return page?.top||0
 }
 function refreshList(){
  const unread=db.rooms.reduce((n,r)=>n+badgeCount(r),0)
  hub.update(unread+db.invites.length)
  const badge=$('header .backCount')
  if(badge){
    const others=unread-badgeCount(room())
    badge.hidden=others<=0
    badge.textContent=others>999?'999+':String(others)
  }
  const hidden=db.rooms.filter(r=>r.archived&&!r.hidden)
  const visibleRooms=db.rooms.filter(r=>!r.hidden&&!!r.archived===archived)
  const currentFolder=folders.render(visibleRooms,archived)
  // This is a shared inbox control. Never move it with a folder or archive row.
  const shelf=$('.inbox>.invShelf')
  const invites=archived?[]:db.invites.filter(r=>match(r.name,filter))
  const invitation=invitationRow({invites,btn,icon,esc,face,get})
  if(shelf._source!==invitation){
    shelf.innerHTML=invitation
    shelf.hidden=!invitation
    shelf._source=invitation
  }
  const restore=activatePage(currentFolder)
  for(const [key,p] of folderPages){
    if(p.id!=='all'&&db.folders&&!db.folders.some(f=>f.id===p.id))folderPages.delete(key)
  }
  applyList(currentFolder,listContent(currentFolder,hidden,visibleRooms),restore===undefined)
  if(restore!==undefined)$('.rows').scrollTop=restore
 }
 function listContent(currentFolder,hidden,available,limit=0){
  const list=currentFolder.list.filter(r=>!filter||match(title(r),filter)||!group(r)&&staffMatch(peer(r),filter,match))
      .sort((a,b)=>(b.pinnedAt||0)-(a.pinnedAt||0)||(latest(b)?.ts||0)-(latest(a)?.ts||0)||
        (!latest(a)?title(a).localeCompare(title(b),'ru'):0))
  const hasArchive=!archived&&currentFolder.id==='all'&&!currentFolder.onlyUnread&&!!hidden.length&&!filter
  if(!limit)inboxTools.update(me,editRooms,archived,list,hasArchive,available)
  let html=hasArchive?inboxTools.archiveRow(hidden):''
  for(const r of limit?list.slice(0,limit):list){
   const m=latest(r)
   const un=unreadCount(r),unseen=!!(un||r.manualUnread)
   const prefix=m&&group(r)?'<span class="previewAuthor">'+esc(m.author===me?'Вы':get(m.author).name)+'</span>':''
   const draft=storage.get(r.id)?.text,pinned=!!r.pinnedAt
   const badgeIcon=m?.file?icon(({voice:'Mic',image:'Image',video:'HubVideo',audio:'Music',file:'FileText'})[type(m.file)],16):''
   const line=activity(r)||(draft&&r.id!==id?`<em>Черновик</em> ${esc(draft)}`:prefix+badgeIcon+esc(m||group(r)?summary(m):sub(r)))
   const name=title(r),when=m?day(m.ts)==='Сегодня'?now(m.ts):day(m.ts):''
   const checked=inboxTools.selected(r.id)
   const check=editRooms?'<span class="roomCheck" aria-hidden="true">'+(checked?icon('Check',17):'')+'</span>':''
   const badge=(un?`<b class="count rowUnread">${un>999?'999+':un}</b>`:r.manualUnread?'<b class="count rowUnread dot" aria-label="Не прочитано"></b>':'')
   const attrs=`data-rid="${esc(r.id)}" `+(editRooms?'aria-pressed="'+checked+'"':'')
   const label=editRooms?'Выбрать · '+name:name
   const muted=r.muted?'<span class="rowMuted" aria-label="Без звука">'+icon('SoundOff',15)+'</span>':''
   const pinMark=pinned?'<span class="pinnedChat rowPin" aria-label="Закреплён">'+icon('Pin',16)+'</span>':''
   const first='<span class="row"><strong class="ell">'+esc(name)+'</strong>'+muted+currentFolder.tag(r)+'<time>'+tick(r,m)+esc(when)+'</time></span>'
   const preview='<span class="row"><span class="prv ell">'+line+'</span><span class="rowState">'+badge+pinMark+'</span></span>'
   const content=btn((editRooms?'pickRoom:':'room:')+r.id,label,check+face(r,56)+'<span class="col">'+first+preview+'</span>','chatRow '+(r.id===id?'active ':'')+(unseen?'hasUnread ':'')+(pinned?'pinned':''),attrs)
   html+=rails.markup(r,content,unseen,editRooms||!!limit)
  }
  return html
 }
 function applyList(currentFolder,html,samePage){
  const target=$('.rows')
  const hits=inboxSearch.update(filter,archived,!!html)
  if(hits&&html)html='<h2 class="gsTitle">Чаты</h2>'+html
  if(html===lastScreen&&!!hits===!!$('.gsResults',target))return
  const prev=new Map($$('.swipeRow,.archiveSlot',target).map(el=>[el.dataset.key,el]))
  const visible=samePage&&target.clientHeight&&!reduced()&&!folders.turning()
  const positions=new Map()
  if(visible)for(const [key,el] of prev)positions.set(key,el.offsetTop)
  const fragment=document.createElement('template')
  fragment.innerHTML=hits?html:html||empty(archived?'В архиве пока нет чатов':currentFolder.onlyUnread?'Нет непрочитанных чатов':currentFolder.id!=='all'?'В папке пока нет чатов':'Создайте первый чат',filter?'Search':'MessageCircle')
  const next=Array.from(fragment.content.children)
  if(hits)next.push(hits)
  next.forEach((node,i)=>{
    const old=prev.get(node.dataset.key)
    if(old&&old._source===node.outerHTML)node=old
    else if(node!==hits)node._source=node.outerHTML
    const here=target.children[i]
    if(here!==node)target.insertBefore(node,here||null)
  })
  while(target.childElementCount>next.length)target.lastElementChild.remove()
  if(visible&&!filter)for(const row of $$('.swipeRow',target)){
    const y=positions.get(row.dataset.key)
    if(y!=null&&row.offsetTop!==y){
      const shift=Math.max(-target.clientHeight,Math.min(target.clientHeight,y-row.offsetTop))
      motion(row,[{transform:'translateY('+shift+'px)'},{transform:'none'}],325)
    }
  }
  lastScreen=html;rails.reconcile()
 }
 function headerKey(r){
  return JSON.stringify([title(r),r.members,r.pending,r.owner,group(r)?r.picture:[peer(r).photo,peer(r).contact?.picture]])
 }
 function chatTop(r){
  const name=title(r),picture=group(r)?face(r,38):ava(peer(r),38)
  const label=`<span class="col"><strong class="ell">${esc(name)}</strong><small class="ell who" aria-live="polite">${subtitle(r)}</small></span>`
  return btn('back','Все чаты',icon('ChevronLeft',25)+'<span class="backCount" hidden></span>','back glass')+
    btn('info',name,label,'identity glass')+
    btn('chatAvatar',(group(r)?'Сведения о группе':'Профиль')+' · '+name,picture,'chatAvatar glass')
 }
 function keepVideo(video){
   const active=playback.current()
   if(!video||active?.media!==video)return
   if(blobUrls.get(active.file.id)===video.src)blobUrls.delete(active.file.id)
   video.onplay=null
   playback.detach(video)
 }
 function release(keepMedia=false){
  stopEntry()
  dissolve.stop()
  groupProfile?.release()
  threadSearch.close()
  sceneGeneration++
  presence.idle();marked.clear();$('main')?.classList.remove('selecting');targets.clear();copyIds=[]
  rec?.destroy();rec=null;releaseRoundLift(false)
  if(keepMedia){
    playGeneration++
    if(playingRound){keepVideo($('video',playingRound));playingRound=null}
  }else stopTrack()
  oldFeed='';fileDraft=null;reply=null;editing=null;nonce='';gestures.reset()
  for(const url of blobUrls.values())URL.revokeObjectURL(url)
  waveObserver?.disconnect();roundObserver?.disconnect();waveCache.clear();loadingBlobs.clear();blobUrls.clear()
 }
 function remember(){
   const input=$('.entry')
   if(id&&input&&!editing)storage.set(id,{text:input.value,reply})
 }
 let openingHit
 async function openHit(node){
   const selection=inboxSearch.selected(node)
   if(!selection)return
   if(rec?.active()||fileDraft||editing)return announce('Сначала завершите запись или отправку сообщения')
   const {hit,pattern,valid}=selection
   const target=db.rooms.find(r=>r.id===hit.room&&!r.hidden)
   if(!target||hit.id<=(target.since?.[me]||0))return announce('Сообщение недоступно')
   const scene=sceneGeneration
   const ready=()=>openingHit===selection&&valid()&&scene===sceneGeneration&&hub.page()==='chats'&&!modal&&!editRooms&&!leaving&&!busy&&!sending&&!fileDraft&&!editing&&!rec?.active()&&!folders.active()&&!themes.active()&&!profile.active()
   openingHit=selection
   $('.inbox .find input').blur()
   node.setAttribute('aria-busy','true')
   try{
     // Assemble a continuous window before navigating. Never flash or mark the latest page as read.
     const loaded=messages(target),pages=[]
     let found=loaded.find(m=>m.id===hit.id),before=loaded[0]?.id
     while(!found&&before>hit.id&&!limit.has(target.id)&&service.history){
       const page=await service.history(target.id,before)
       if(!ready())return
       if(!page.length||page[0].id>=before)break
       pages.push(page)
       found=page.find(m=>m.id===hit.id)
       before=page[0].id
     }
     if(!ready())return
     if(!found||found.deleted||![found.text,found.file?.transcript,found.file?.name].some(t=>t&&t.search(pattern)>=0)){
       announce('Сообщение изменено или недоступно')
       await refresh(true)
       return
     }
     if(pages.length)history.set(target.id,pages.reverse().flat().concat(history.get(target.id)||[]))
     if(found.file?.voice&&found.file.transcript?.search(pattern)>=0)openTexts.add(found.id)
     showRoom(target.id,{mid:found.id,pattern})
   }catch(error){
     if(ready())fail(error)
   }finally{
     node.removeAttribute('aria-busy')
     if(openingHit===selection)openingHit=null
   }
 }
 // Only slide in from the empty state. A thread switch reuses the visible pane.
 let entrySlide
 function stopEntry(){
   if(!entrySlide)return
   const {animation,layout,base}=entrySlide
   entrySlide=null
   animation.cancel()
   layout.classList.remove('enteringRoom')
   base?.remove()
 }
 function slideIn(main,placeholder){
   const layout=main.parentElement
   layout.classList.add('enteringRoom')
   // Keep the original placeholder in place until the first thread covers it.
   let base
   if(placeholder){
     base=document.createElement('div')
     base.className='roomBase'
     base.inert=true
     base.setAttribute('aria-hidden','true')
     base.append(placeholder)
     main.before(base)
   }
   const animation=main.animate([
     {transform:'translate3d(100%,0,0)'},{transform:'translate3d(0,0,0)'}
   ],{duration:320,easing:'cubic-bezier(.22,.74,.24,1)',fill:'backwards'})
   entrySlide={animation,layout,base}
   const finish=()=>{if(entrySlide?.animation===animation)stopEntry()}
   animation.finished.then(finish,finish)
 }
 function showRoom(next,go,animate=true){
   if(sending||destroyed)return
   const entering=animate&&next&&!id&&!reduced()&&!document.hidden
   folders.close();themes.close()
   if(profile.active()&&hub.page()==='chats')profile.release()
   if(leaving){leaving.cancel();leaving=null}
   $('.layout').classList.remove('revealing')
   if(next){if(editRooms)setEditRooms(false);hub.showTab('chats',false)}
   remember();closeOverlay();release(true);id=next;presence.enter(id)
   const r=room(),el=$('main')
   const placeholder=entering&&el.querySelector(':scope>.teamPlaceholder')
   themes.refresh()
   $('.layout').classList.toggle('inside',!!r)
   if(!r){id=null;el.innerHTML=teamPlaceholder(icon,'chats');refreshList();return}
   el.innerHTML=`<div class="paper"></div><header>${chatTop(r)}</header><div class="pinBar" hidden></div>
   <div class="batchHead" hidden></div>
   <div class="scroll feed" role="log" aria-label="Переписка"></div>${ib('bottom','К последним сообщениям','ArrowDown','toBottom glass')}
   <div class="batch" hidden></div><footer><div class="compose">
   ${btn('plus','Прикрепить',icon('Paperclip',23)+icon('X',24),'ic glass plus')}
   <div class="write glass"><div class="refSpace"><div class="ref" hidden></div></div><textarea rows="1" class="entry" placeholder="Сообщение" aria-label="Сообщение" maxlength="4000"></textarea></div>
   <div class="recordArea" hidden></div>
   ${ib('mic','Записать голосовое','Mic','glass mic',22)}${ib('send','Отправить','ArrowUp','send',24)}</div>
   <div class="attach" hidden></div>
   <input type="file" class="upload" hidden><input type="file" class="camera" accept="image/*" capture="environment" hidden></footer>`
   refreshList()
   const input=$('.entry')
   const saved=storage.get(id);input.value=saved?.text||'';reply=saved?.reply||null
   input.oninput=()=>{nonce='';fit();remember();presence.typing(!!input.value.trim())}
   input.onblur=()=>presence.idle()
   input.onfocus=()=>closeAttach()
   input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!matchMedia('(pointer:coarse)').matches){e.preventDefault();submit()}}
   for(const node of $$('.upload,.camera'))node.onchange=()=>{const f=node.files?.[0];node.value='';if(f)choose(f)}
   rec=wireRecorder({button:$('.mic'),host:$('.recordArea'),haptic,icon,onReady:(file,duration,round=false)=>{if(choose(file,!round,duration,round))submit()},onError:announce,onMode(mode,video){
     presence.recording(mode==='recording'&&!video)
     const is=mode!=='idle'
     if(is){closeAttach();stopTrack()}
     $('.compose')?.classList.toggle('recording',is)
     if($('.recordArea'))$('.recordArea').hidden=!is
   }})
   const feed=$('.feed')
   atEnd=true
   feed.onscroll=()=>{const d=gap();atEnd=d<44;$('.toBottom')?.classList.toggle('show',d>180);if(d<32)readLast()}
   feed.oncontextmenu=e=>{const row=e.target.closest('[data-mid]');if(row){e.preventDefault();gestures.reset();options(+row.dataset.mid)}}
   if(r.manualUnread)marks.delete(id)
   renderRef();fit();paint(true,!!go);syncUI()
   if(go){
     jump(go.mid,go.pattern)
     atEnd=gap()<44
     if(atEnd)readLast()
   }
   if(entering&&el.animate)slideIn(el,placeholder)
   if(r.manualUnread&&!r.messages.length){
     const actor=me
     service.act({op:'markRoom',room:id,unread:false}).then(()=>{
       if(!destroyed&&me===actor){r.manualUnread=false;r.unread=0;refreshList()}
     }).catch(fail)
   }
 }
 function finishBack(){
   showRoom(null)
   host.onChange?.({page:'inbox',role:get(me).role})
 }
 async function leaveChat(){
   if(!id||leaving||busy||sending||destroyed)return
   const main=$('main')
   if(reduced()||!main.animate){finishBack();return}
   $('.entry')?.blur()
   // A quick return may interrupt entry. Continue from the visible position.
   const start=getComputedStyle(main).transform
   stopEntry()
   $('.layout').classList.add('revealing')
   const animation=leaving=main.animate([
     {transform:start},{transform:'translate3d(100%,0,0)'}
   ],{duration:300,easing:'cubic-bezier(.25,.65,.3,1)',fill:'both'})
   try{await animation.finished}catch{}finally{
     if(leaving===animation&&!destroyed){leaving=null;animation.cancel();finishBack()}
   }
 }
 function gap(){const f=$('.feed');return f?f.scrollHeight-f.clientHeight-f.scrollTop:0}
 function bottom(){const f=$('.feed');if(f)f.scrollTop=f.scrollHeight}
 function fit(){
  const t=$('.entry');if(!t)return
  const down=gap()<48
  t.style.height='auto';t.style.height=Math.min(116,t.scrollHeight)+'px'
  const have=!!(t.value.trim()||fileDraft||editing)
  $('.mic').disabled=!!host.isCallActive?.();$('.mic').hidden=have
  $('.send').hidden=!have;$('.send').disabled=sending||(!t.value.trim()&&!fileDraft)
  $('.plus').disabled=!!editing||sending
  if(down)bottom()
 }
 function renderRef(){
  const row=$('.ref');if(!row)return
  if(reply&&msg(reply)?.deleted){reply=null;remember()}
  const space=row.parentElement,mid=editing||reply,m=msg(mid)
  let html=''
  if(mid){
    const title=editing?'Изменить сообщение':m?'Ответ · '+get(m.author).name:'Ответ на сообщение'
    const text=m?summary(m):'Перейти к оригиналу'
    html='<div class="refLine">'+btn('jump:'+mid,'Перейти к сообщению · '+title,
      '<strong class="ell">'+esc(title)+'</strong>'+ell(text),'refSource')+
      ib('clear',editing?'Отменить изменение':'Отменить ответ','X','refClose',17)+'</div>'
  }
  if(fileDraft){
    const f=fileDraft.file
    html+='<div class="refLine refAttachment"><div class="refSource"><strong class="ell">'+
      (fileDraft.voice?'Голосовое · '+duration(Math.round(fileDraft.duration)):'Вложение · '+bytes(f.size))+
      '</strong>'+ell(f.name)+'</div>'+ib(mid?'clearFile':'clear','Убрать вложение','X','refClose',17)+'</div>'
  }
  if(row._content===html)return
  const follow=gap()<48,start=space.offsetHeight
  space.getAnimations?.().forEach(a=>a.cancel())
  row._content=html;row.hidden=!html;row.innerHTML=html
  const end=space.offsetHeight
  if(start!==end){
    const anim=motion(space,[{height:start+'px'},{height:end+'px'}],end>start?265:185)
    if(anim&&follow){
      const observer=new ResizeObserver(()=>{if(space.isConnected)bottom()})
      observer.observe(space)
      const done=()=>observer.disconnect()
      anim.finished.then(done,done)
    }
    if(follow)bottom()
  }
  if(html)motion(row,[{opacity:.15,transform:'translateY(7px)'},{opacity:1,transform:'none'}],210)
 }
 function choose(f,voice=false,duration=0,round=false){
  closeAttach()
  if(!f.size||f.size>10*1024*1024){announce('Выберите непустой файл до 10 МБ');return false}
  fileDraft={file:f,voice,duration,round};nonce='';renderRef();fit();return true
 }
 function closeAttach(){const tray=$('.attach');if(tray){tray.hidden=true;$('.plus').classList.remove('turned')}}
 function openAttach(){
  const tray=$('.attach')
  if(!tray.hidden)return closeAttach()
  const down=gap()<48
  $('.entry').blur();$('.plus').classList.add('turned')
  tray.innerHTML=[['photos','Images','Фото и видео'],['camera','Camera','Камера'],['docs','File','Файл']].map(([a,i,t])=>btn(a,t,icon(i,24)+t)).join('')
  tray.hidden=false;if(down)bottom()
 }


 const waveCache=new Map(), waveBars=40
 function waveform(file){
   const bars=file.waveform
   if(Array.isArray(bars)&&bars.length>0&&bars.length<=waveBars&&bars.every(Number.isFinite)){
     return bars.map(h=>Math.max(2,Math.min(16,h)))
   }
   return waveCache.get(file.id)
 }
 const voiceIcon=playing=>playing?icon('Pause',23):
   '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M5.5 4.3Q5.5 2 7.5 3.2L20.9 11Q22.6 12 20.9 13L7.5 20.8Q5.5 22 5.5 19.7Z"/></svg>'
 const voiceTextIcon='<svg width="22" height="22" viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 11h7m-3.5-3.5L9 11l-3.5 3.5M12 15l3.35-8.5q.35-.9.7 0l3.35 8.5m-6.1-3h4.8"/></svg>'
 function voiceHtml(m){
  const f=m.file,shown=openTexts.has(m.id), ready=!!f.transcript,live=track?.room===id&&track.id===m.id&&!track.audio.paused
  const label=ready?(shown?'Свернуть текст':'Расшифровать'):({failed:'Не удалось распознать речь',off:'Расшифровка недоступна',queued:'Распознаём речь…'})[f.asr]||'Обработка…'
  const wave=waveform(f)||Array(waveBars).fill(2)
  const controls=btn('play:'+m.id,live?'Пауза':'Воспроизвести',voiceIcon(live),'play')+
  `<div class="rail"><div class="peaks" aria-hidden="true">${wave.map(h=>`<i style="height:${h}px"></i>`).join('')}</div><input aria-label="Перемотка" type="range" min="0" max="1000" value="0" data-seek="${m.id}"><small>${duration(Math.round(f.duration||0))}</small></div>`+
  (ready?btn('transcript:'+m.id,label,shown?icon('ChevronUp',20):voiceTextIcon,'letters '+(shown?'on':''),'aria-expanded="'+shown+'"'):'')
  return `<div class="audioRow">${controls}${btn('rate:'+m.id,'Скорость воспроизведения',rate+'×','rate','hidden')}</div>${shown&&ready?`<div class="transcript">${messageText(f.transcript,esc,externalSharing)}</div>`:!ready?`<small class="asr">${label}</small>`:''}`
 }
 // Decode once per visible voice note. Keep the waveform when playback stops or the feed repaints.
 async function decodeWave(file,blob,scene){
   if(!window.OfflineAudioContext||!blob.arrayBuffer)return
   const ctx=new OfflineAudioContext(1,1,16000)
   const buf=await ctx.decodeAudioData(await blob.arrayBuffer())
   if(scene!==sceneGeneration||destroyed||!blobUrls.has(file.id))return
   const data=buf.getChannelData(0),part=data.length/waveBars
   const levels=Array.from({length:waveBars},(_,i)=>{
     let peak=0
     for(let j=Math.floor(i*part);j<Math.floor((i+1)*part);j+=4)peak=Math.max(peak,Math.abs(data[j]))
     return peak
   })
   const max=Math.max(...levels)||1
   const heights=levels.map(l=>Math.max(2,Math.round(16*l/max)))
   waveCache.set(file.id,heights)
   for(const seek of $$('.feed [data-seek]')){
     if(msg(+seek.dataset.seek)?.file?.id!==file.id)continue
     $$('.peaks i',seek.closest('.rail')).forEach((el,i)=>el.style.height=heights[i]+'px')
   }
 }
 const waveObserver=window.IntersectionObserver&&!navigator.connection?.saveData?new IntersectionObserver(entries=>{
   for(const {isIntersecting,target} of entries){
     if(!isIntersecting||!target.isConnected)continue
     waveObserver.unobserve(target)
     const f=msg(+target.dataset.seek)?.file
     if(f?.voice&&!waveform(f)&&f.size<=1024*1024&&f.duration<=90)getUrl(f).catch(()=>{})
   }
 }):null

 // The preview is silent. Only the tapped note can own audio, like a voice note.
 let playingRound=null,roundLift=null
 function roundHtml(m){
   const length=duration(Math.ceil(m.file.duration))
   return '<div class="roundFrame">'+btn('round:'+m.id,'Воспроизвести видеосообщение · '+length,
     `<video muted playsinline loop preload="metadata" aria-hidden="true"></video>
      <svg viewBox="0 0 100 100" aria-hidden="true"><circle class="roundProgress" cx="50" cy="50" r="49" pathLength="100" transform="rotate(-90 50 50)"/><circle class="roundDot" cx="50" cy="1" r="1.45"/></svg>
      <span class="roundResume" aria-hidden="true"><svg width="20" height="22" viewBox="0 0 20 22"><path fill="white" d="M2 3.2Q2 .1 4.8 1.7L18 9.3Q20.8 11 18 12.7L4.8 20.3Q2 21.9 2 18.8Z"/></svg></span>
      <span class="roundTime"><svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M2 6h2l4-3v10l-4-3H2Z" fill="currentColor" stroke="none"/><path d="m10.5 6 4 4m0-4-4 4"/></svg><small>${length}</small></span>`,
     'roundNote','data-note="'+m.id+'"')+
     '<input class="roundSeek" type="range" min="0" max="1000" value="0" step="1" aria-label="Перемотка видеосообщения">'+
     '<svg class="roundDial" aria-hidden="true" viewBox="0 0 100 100"><circle cx="50" cy="50" r="48"/></svg></div>'
 }
 function roundDuration(key,v){
   return Number.isFinite(v.duration)&&v.duration>0?v.duration:msg(key.dataset.note)?.file?.duration||1
 }
 function updateRound(key){
   const v=$('video',key),preview=v.muted
   const total=roundDuration(key,v)
   const elapsed=preview?0:v.currentTime
   const part=Math.min(1,elapsed/total)
   $('.roundProgress',key).style.strokeDashoffset=100-100*part
   $('.roundDot',key).setAttribute('transform','rotate('+(360*part)+' 50 50)')
   const seek=key.nextElementSibling
   if(!seek)return
   seek.value=1000*part
   seek.setAttribute('aria-valuetext',duration(elapsed)+' из '+duration(Math.ceil(total)))
   $('small',key).textContent=duration(Math.ceil(Math.max(0,total-elapsed)))
   const audible=!preview&&!v.paused
   if(audible!==key.hasAttribute('data-sound')){
     key.toggleAttribute('data-sound',audible)
     key.setAttribute('aria-label',audible?'Пауза':'Воспроизвести видеосообщение')
   }
 }
 function resetRound(){
   if(!playingRound)return
   const key=playingRound,v=$('video',key)
   playingRound=null
   key.classList.remove('expanded','scrubbing')
   v.pause();v.muted=true;v.loop=true
   if(v.readyState)v.currentTime=0
   updateRound(key)
   if(key.isConnected&&key.hasAttribute('data-visible')&&!destroyed)previewRound(key,true)
 }
 async function toggleRound(key){
   const file=msg(key.dataset.note)?.file
   if(!file?.round||rec?.active()||host.isCallActive?.())return
   const v=$('video',key)
   if(playingRound===key&&!v.paused){v.pause();return}
   if(playingRound!==key){
     stopTrack()
     playingRound=key
     const gen=playGeneration
     try{
       if(!v.src)v.src=await getUrl(file)
       if(gen!==playGeneration||playingRound!==key||!key.isConnected||document.hidden)return
       v.pause();v.loop=false;v.muted=false;v.currentTime=0
       playback.video(id,msg(key.dataset.note),v)
       key.classList.add('expanded')
       const reveal=()=>{if(playingRound===key)key.scrollIntoView({block:'nearest',inline:'nearest'})}
       // A child's progress animation can finish while the circle is still growing.
       const resize=key.getAnimations().find(a=>a.transitionProperty==='width')
       if(resize)resize.finished.then(reveal,reveal)
       else reveal()
     }catch(e){if(playingRound===key){resetRound();throw e}return}
   }
   if(roundLift?.key===key)return
   try{await v.play()}catch(e){
     if(playingRound===key&&e.name!=='AbortError'){stopTrack();announce('Не удалось воспроизвести видеосообщение')}
   }
 }
 async function previewRound(key,visible){
   const v=$('video',key)
   key.toggleAttribute('data-visible',visible)
   if(!visible){if(key!==playingRound)v.pause();return}
   if(key===playingRound||navigator.connection?.saveData)return
   const f=msg(key.dataset.note)?.file
   if(!f?.round)return
   try{
     const url=await getUrl(f)
     if(!key.isConnected||!key.hasAttribute('data-visible')||key===playingRound)return
     if(!v.src)v.src=url
     if(roundLift?.key!==key&&!reduced()&&!document.hidden&&!host.isCovered?.()&&!rec?.active()&&!host.isCallActive?.())await v.play()
   }catch{} // Autoplay may be disabled. The button can still start playback.
 }
 const roundObserver=window.IntersectionObserver?new IntersectionObserver(items=>{
   for(const {target,isIntersecting} of items)if(target.isConnected)previewRound(target,isIntersecting)
 }):null
 function bindRoundDial(key){
   const seek=key.nextElementSibling,dial=seek.nextElementSibling
   const video=$('video',key)
   let pointer=null
   function move(e){
     if(pointer!==e.pointerId||key!==playingRound||!key.isConnected)return
     const box=dial.getBoundingClientRect()
     const x=e.clientX-box.left-box.width/2,y=e.clientY-box.top-box.height/2
     if(Math.hypot(x,y)<box.width*.26)return
     // The stroke starts at noon and advances clockwise.
     const turn=Math.atan2(x,-y)/(2*Math.PI)
     const part=turn<0?1+turn:turn
     video.currentTime=roundDuration(key,video)*part
     updateRound(key)
   }
   function release(e){
     if(pointer!==e.pointerId)return
     pointer=null
     key.classList.remove('scrubbing')
   }
   dial.onpointerdown=e=>{
     if(e.button!==0||!e.isPrimary||key!==playingRound||roundLift||marked.size)return
     e.preventDefault()
     pointer=e.pointerId
     dial.setPointerCapture(pointer)
     key.classList.add('scrubbing')
     move(e)
   }
   dial.onpointermove=move
   dial.onpointerup=dial.onpointercancel=dial.onlostpointercapture=release
   dial.oncontextmenu=e=>e.preventDefault()
   seek.oninput=()=>{
     if(key!==playingRound)return
     video.currentTime=roundDuration(key,video)*Number(seek.value)/1000
     updateRound(key)
   }
 }
 function bindRounds(feed,previous){
   roundObserver?.disconnect()
   for(let key of $$('.roundNote',feed)){
     const old=previous.get(key.dataset.note)
     if(old){
       // Keep the same decoder and playback position across reactions and new messages.
       key.replaceWith(old);key=old
     }else{
       const video=$('video',key),current=playback.current()
       if(current?.room===id&&current.id===+key.dataset.note&&current.file.round&&current.owned){
         playingRound=key
         key.classList.add('expanded')
         playback.attach(current.media,video)
         blobUrls.set(current.file.id,current.media.src)
       }else video.muted=true
     }
     if(playingRound===key)updateRound(key)
     bindRoundDial(key)
     if(roundObserver)roundObserver.observe(key)
     else previewRound(key,true)
   }
   if(playingRound&&!feed.contains(playingRound))stopTrack()
 }
 function fileHtml(m){
   const f=m.file,t=type(f);if(!f)return ''
   if(t==='voice')return voiceHtml(m)
   if(t==='video'&&f.round)return roundHtml(m)
   if(t==='image'||t==='video')return btn('view:'+m.id,'Открыть '+f.name,t==='video'?icon('CirclePlay',46):`<img loading="lazy" alt="${esc(f.name)}" data-img="${m.id}">`,'media')
   return btn((t==='audio'?'view:':'save:')+m.id,f.name,icon(t==='audio'?'Music':'FileText',23)+`<span class="col">${ell(f.name)}<small>${bytes(f.size)}</small></span>`+icon(t==='audio'?'Play':'Download',17),'file')
 }
 function folderCard(m){
   const f=db.folders?.find(f=>f.id===m.folder.id)
   const label=f?'Открыть папку':'Добавить папку'
   const name=esc(f?.name||m.folder.name)
   return btn('openFolder:'+m.id,label+' · '+(f?.name||m.folder.name),
     '<i>'+icon(f?'FolderRead':'FolderNew',25)+'</i><span class="col"><strong>'+name+'</strong><span>'+label+'</span></span>'+icon('ChevronRight',16),'folderCard')
 }

 function reactionRow(m){
   if(m.deleted)return ''
   return Object.entries(m.reactions||{}).filter(([,ids])=>ids.length).map(([emoji,ids])=>{
     const mine=ids.includes(me)
     const faces=ids.length<=3?ids.map(uid=>ava(get(uid),24)).join(''):'<b>'+ids.length+'</b>'
     const people=ids.length<=3?ids.map(uid=>uid===me?'Вы':get(uid).name).join(', '):String(ids.length)
     return btn('react:'+m.id+':'+emoji,emoji,'<span class="reactionIcon">'+esc(emoji)+'</span>'+faces,
       'react'+(mine?' mine':''),'aria-pressed="'+mine+'" aria-description="'+esc(people)+'"')
   }).join('')
 }

 function bubble(r,m,prev,next){
   const own=m.author===me,sender=get(m.author),first=prev?.author!==m.author||m.ts-prev.ts>180000,last=m.author!==next?.author||next?.ts-m.ts>180000
   const ref=m.reply?msg(m.reply):null
   const mark=m.reply&&!ref?.deleted?btn('jump:'+m.reply,'К сообщению',`<strong>${esc(ref?get(ref.author).name:'Цитата')}</strong>${ell(ref?summary(ref):'Сообщение недоступно')}`,'quote'):''
   const reacts=reactionRow(m)
   const stamp=`<time>${m.edited?'изм. ':''}${now(m.ts)}${tick(r,m)}</time>`
   const metadata=reacts?`<div class="messageMeta"><div class="reactions">${reacts}</div>${stamp}</div>`:stamp
   const author=first&&group(r)&&!own
   const txt=m.folder?mark+folderCard(m):mark+fileHtml(m)+(m.text?`<span class="words">${messageText(m.text,esc,externalSharing)}</span>`:'')
   return `<div class="line ${own?'self':''} ${last?'tail':''} ${first?'start':''} ${group(r)?'isGroup':''}" data-mid="${m.id}">
    ${group(r)&&!own&&last?btn('person:'+m.author,sender.name,ava(sender,29),'miniav'):''}
    <div class="bub ${type(m.file)}">${author?`<b class="author">${esc(sender.name)}</b>`:''}${m.forwarded?'<span class="forwarded">'+icon('Forward',14)+'Переслано</span>':''}${txt}${metadata}${ib('options:'+m.id,'Действия с сообщением','Ellipsis','bubbleActions',16)}</div></div>`
 }
 function paint(force=false,locating=false){
   const r=room(),feed=$('.feed');if(!feed||!r)return
   const down=gap()<95,top=feed.scrollTop
   const loaded=messages(r),list=loaded.filter(m=>!m.deleted)
   let html=!service.demo&&!limit.has(id)&&loaded.length>=100?btn('older','Показать предыдущие','Предыдущие сообщения','older'):''
   list.forEach((m,i)=>{
     if(!i||day(m.ts)!==day(list[i-1].ts))html+=`<div class="day">${day(m.ts)}</div>`
     html+=bubble(r,m,list[i-1],list[i+1])
   })
   html=html||empty('Сообщений пока нет','MessageCircle')
   if(force||html!==oldFeed){
    const remaining=new Set(list.map(m=>String(m.id))),edge=feed.getBoundingClientRect().top
    const pinned=$$('[data-mid]',feed).find(e=>remaining.has(e.dataset.mid)&&e.getBoundingClientRect().bottom>=edge)
    const offset=pinned?.getBoundingClientRect().top
    const oldIds=new Set($$('[data-mid]',feed).map(e=>e.dataset.mid))
    const previousRounds=new Map($$('.roundNote',feed).map(el=>[el.dataset.note,el]))
    oldFeed=html;feed.innerHTML=html
    bindRounds(feed,previousRounds)
    // A snapshot can replace the source row while its menu is still open.
    if(modal==='options')$('[data-mid="'+menuId+'"]',feed)?.classList.add('menuSource')
    waveObserver?.disconnect()
    if(waveObserver)for(const seek of $$('[data-seek]',feed))waveObserver.observe(seek)
    if(!force)for(const e of $$('[data-mid]',feed))if(!oldIds.has(e.dataset.mid))e.classList.add('newMessage')
    for(const img of $$('img[data-img]',feed)){
      const f=msg(img.dataset.img)?.file;if(f)getUrl(f).then(url=>{if(img.isConnected)img.src=url}).catch(()=>{})
    }
    updatePlay()
    if(!locating&&(force||down))bottom()
    else if(pinned){const target=$('[data-mid="'+pinned.dataset.mid+'"]');feed.scrollTop=target?top+(target.getBoundingClientRect().top-offset):top}
    if(marked.size)renderPick()
    if(!locating&&(force||down))readLast()
   }
   if(threadSearch.active())threadSearch.update()
 }
 let marks=new Map()
 function readLast(){
   const r=room(),m=r?.messages.at(-1),rid=id,actor=me
   if(!m||threadSearch.active()||themes.active()||groupProfile?.active()||profile?.active()||root.inert||document.hidden||host.isCovered?.()||leaving||modal||$('.layout').inert||!$('.feed')||gap()>48||(!r.manualUnread&&+r.read[me]>=m.id)||marks.get(rid)>=m.id)return
   marks.set(rid,m.id)
   service.act({op:'read',room:rid,id:m.id}).then(()=>{
     if(destroyed||actor!==me)return
     r.read[me]=m.id;r.unread=0;r.manualUnread=false
     if(!destroyed)refreshList()
   }).catch(()=>marks.delete(rid))
 }
 function jump(mid,pattern){
   const n=$('.feed [data-mid="'+mid+'"]')
   if(!n)return announce('Сообщение недоступно')
   const feed=$('.feed'),box=feed.getBoundingClientRect()
   let focus=n
   if(pattern){
     n.classList.add('gsTarget')
     const first=highlightMatch($('.bub',n),msg(mid),pattern,esc)
     if(first&&n.offsetHeight>box.height)focus=first
     setTimeout(()=>{
       n.classList.remove('gsTarget')
       if(!n.isConnected||threadSearch.active())return
       for(const el of $$('.tsExtra',n))el.remove()
       for(const el of $$('.tsMarked',n))clearMessageMarks(el)
     },2700)
   }
   const item=focus.getBoundingClientRect()
   const dest=feed.scrollTop+item.top-box.top-Math.max(8,(box.height-item.height)/2)
   feed.scrollTo({top:dest,behavior:pattern||reduced()?'instant':'smooth'})
   clearTimeout(n._highlight)
   for(const prev of $$('.line.blink',feed))prev.classList.remove('blink')
   n.classList.add('blink')
   n._highlight=setTimeout(()=>n.classList.remove('blink'),1700)
 }
 const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
 const loadingBlobs=new Map()
 async function getUrl(f){
   const which=id,scene=sceneGeneration
   if(blobUrls.has(f.id))return blobUrls.get(f.id)
   if(!loadingBlobs.has(f.id))loadingBlobs.set(f.id,service.blob(f))
   const pending=loadingBlobs.get(f.id)
   let blob
   try{blob=await pending}finally{if(loadingBlobs.get(f.id)===pending)loadingBlobs.delete(f.id)}
   if(scene!==sceneGeneration||which!==id||destroyed||!room()||!messages(room()).some(m=>m.file?.id===f.id))throw Error('Файл недоступен')
   if(!blobUrls.has(f.id)){
     blobUrls.set(f.id,typeof blob==='string'?blob:URL.createObjectURL(blob))
     if(f.voice&&!waveform(f))decodeWave(f,blob,scene).catch(()=>{})
   }
   return blobUrls.get(f.id)
 }
 function updatePlay(){
   if(!track||track.room!==id)return
   const el=$('[data-mid="'+track.id+'"] .audioRow');if(!el)return
   const a=track.audio,sec=Number.isFinite(a.duration)&&a.duration>0?a.duration:msg(track.id)?.file?.duration||1
   const part=a.currentTime/sec
   const key=a.paused?'Play':'Pause'
   if($('.play',el).dataset.key!==key){
    $('.play',el).innerHTML=voiceIcon(!a.paused);$('.play',el).dataset.key=key
    $('.play',el).setAttribute('aria-label',a.paused?'Воспроизвести':'Пауза')
   }
   $('input',el).value=part*1000
   $('small',el).textContent=duration(Math.round(Math.max(0,sec-a.currentTime)))
   const speed=$('.rate',el.parentElement)
   if(speed){
    speed.hidden=a.paused
    if(speed.textContent!==rate+'×')speed.textContent=rate+'×'
    speed.setAttribute('aria-label','Скорость воспроизведения '+rate+'×')
   }
   const points=$$('.peaks i',el)
   points.forEach((bar,i)=>bar.classList.toggle('heard',i<points.length*part))
 }
 function stopTrack(){
   playGeneration++
   playback?.stop()
   resetRound()
 }
 async function play(k,jumpTo){
   const m=msg(k)
   if(!m?.file||rec?.active())return
   if(playingRound)stopTrack()
   await playback.audio(id,m,jumpTo)
 }
 function validatePlayback(){
   const current=playback.current()
   if(!current)return
   const r=db.rooms.find(x=>x.id===current.room)
   if(!r||r.hidden||current.id<=Number(r.since?.[me]||0))return stopTrack()
   const check=m=>{
     if(playback.current()===current&&(!m||m.deleted||m.file?.id!==current.file.id))stopTrack()
   }
   const msg=messages(r).find(m=>m.id===current.id)
   if(msg||!service.history||!r.messages.length||current.id>=r.messages[0].id)return check(msg)
   // Shared media can precede the loaded page. Check its visibility on archive changes.
   if(current.checkedRev===r.historyRev&&current.checked)return
   current.checked=true;current.checkedRev=r.historyRev
   service.history(r.id,current.id+1).then(page=>check(page.find(m=>m.id===current.id))).catch(err=>{
     current.checked=false
     if(err.status===403||err.status===404)check(null)
   })
 }
 function dialog(name,label,html,small=false,groupPage=false){
   gestures.reset()
   if(groupPage&&groupProfile.active()){
     modal=name
     groupProfile.edit(label,html)
     return
   }
   if(groupProfile.editing())closeOverlay()
   if(groupProfile.active())$('.groupProfile').inert=true
   const layer=$('.overlay');modal=name;layer.hidden=false;layer.className='overlay '+(small?'small':'')
   layer.innerHTML=`<section class="panel" role="dialog" aria-modal="true" aria-label="${esc(label)}"><div class="panelTop"><h2>${esc(label)}</h2>${ib('close','Закрыть','X','quiet',18)}</div>${html}</section>`
   $('.inbox').inert=true;$('main').inert=true;$('.hubPane').inert=true;$('.hubDock').inert=true
   $('.opt button,.panelTop button',layer)?.focus({preventScroll:true})
 }
 function closeOverlay(resumeRound=true){
   if(modal==='invites'){
     inviteExit?.cancel();inviteExit=null
     const stage=$('.invStage')
     stage?.getAnimations().forEach(a=>a.cancel())
     if(stage)stage.className='overlay'
   }
   endPreview()
   if(!modal||destroyed)return
   if(modal==='options'){
     $('.feed .menuSource')?.classList.remove('menuSource')
     const original=$('.feed [data-mid="'+menuId+'"] .bub'),lift=$('.lifted')
     if(roundLift){
       const key=roundLift.key
       if(key.isConnected&&lift&&!reduced())moveRoundLift(key,lift.getBoundingClientRect(),key.getBoundingClientRect(),195)
       releaseRoundLift(resumeRound||$('video',key).muted)
     }else if(original&&lift&&!reduced()){
       const start=lift.getBoundingClientRect(),end=original.getBoundingClientRect()
       const dx=lift.classList.contains('self')?start.right-end.right:start.left-end.left
       const dy=Math.max(-130,Math.min(130,start.top-end.top))
       motion(original,[{transform:'translate('+dx+'px,'+dy+'px)'},{transform:'none'}],195)
     }
   }
   if(modal==='media')keepVideo($('.overlay .preview video'))
   const layer=$('.overlay');layer.hidden=true;layer.replaceChildren()
   groupProfile.restore()
   if(groupProfile.active())$('.groupProfile').inert=false
   $('.inbox').inert=false;$('main').inert=groupProfile.active();$('.hubPane').inert=false;$('.hubDock').inert=false;modal='';menuId=null;query=''
 }
 function person(u,action,right='',note=''){
   const label=note||role(u)
   return btn(action,u.name+' · '+label,ava(u,42)+`<span class="col"><strong class="ell">${esc(u.name)}</strong><small>${esc(label)}</small></span>`+right,'person')
 }
 function picker(kind){
   const add=kind==='add',direct=kind==='new'
   selected.clear();query='';gname=''
   dialog(kind,add?'Добавить участников':direct?'Новый чат':'Новая группа',
   `${kind==='group'?'<input class="gname field" maxlength="80" placeholder="Название группы" aria-label="Название группы">':''}
   <label class="find">${icon('Search',18)}<input type="search" aria-label="Найти сотрудника" placeholder="Имя, @юзернейм или ID" maxlength="70"></label>
   ${direct?btn('group','Создать группу',icon('UsersRound',22)+'Создать группу'+icon('ChevronRight',16),'groupBtn'):''}
   <div class="people scroll"></div>${direct?'':'<div class="pickerFoot"><small></small>'+btn('commit','Подтвердить','','primary')+'</div>'}`,false,add)
   $(add?'.gpEditor .find input':'.panel .find input').oninput=e=>{query=e.target.value;pickRows()}
   if($('.gname'))$('.gname').oninput=e=>{gname=e.target.value;pickFooter()}
   pickRows()
 }
 function pickRows(){
   const direct=modal==='new'
   const list=db.users.filter(u=>u.id!==me&&!u.extra&&!u.aside&&(staffMatch(u,query,match)||match(role(u),query))&&!(modal==='add'&&[...room().members,...room().pending].includes(u.id)))
   $('.people').innerHTML=list.map(u=>person(u,(direct?'dm:':'select:')+u.id,
    direct?icon('ChevronRight',17):`<i class="select ${selected.has(u.id)?'chosen':''}">${selected.has(u.id)?icon('Check',15):''}</i>`,
    role(u)+(!direct&&inviteOnly(u)?' · По приглашению':''))).join('')||empty(query?'Никого не нашли':'Все сотрудники уже в группе','UsersRound')
   pickFooter()
 }
 function pickFooter(){
   if(!$('.pickerFoot'))return
   const invite=[...selected].filter(u=>inviteOnly(get(u))).length,total=selected.size
   $('.pickerFoot small').textContent=invite?'Сразу войдут · '+(total-invite)+'   По приглашению · '+invite:''
   const b=$('.pickerFoot button')
   b.textContent=(modal==='add'?(invite===total&&total?'Пригласить':'Добавить'):'Создать группу')+(total?' · '+total:'')
   b.disabled=!total||(modal==='group'&&!gname.trim())
 }
 let inviteView=null,inviteExit=null
 function endPreview(animate=false){
   const data=inviteView
   if(!data)return
   inviteView=null;clearTimeout(data.timer)
   const {el,deck,k}=data
   deck.inert=false
   el.inert=true
   const done=()=>{
     el.remove()
     if(animate&&!inviteView&&deck.isConnected){
       const cards=$$('.invCard',deck)
       const target=cards.find(c=>c.dataset.invId===k)||cards[0]
       target?.focus({preventScroll:true})
     }
   }
   const anim=animate&&motion(el,[{transform:'none'},{transform:'translateX(100%)'}],265)
   if(anim)anim.finished.then(done,done);else done()
 }
 function leaveInvites(){
   if(inviteExit)return
   if(inviteView&&!inviteView.direct){endPreview(true);return}
   const stage=$('.invStage')
   if(!stage)return
   const done=()=>{
     if(modal!=='invites')return
     closeOverlay();readLast()
     $('.invBundle')?.focus({preventScroll:true})
   }
   inviteExit=motion(stage,[{transform:'none'},{transform:'translateX(100%)'}],265)
   if(inviteExit)inviteExit.finished.then(done,()=>{})
   else done()
 }
 async function previewInvite(k,direct=false){
   const invite=db.invites.find(i=>i.id===k),deck=$('.invDeck')?.parentElement
   if(!invite||!deck||modal!=='invites'||inviteExit)return
   endPreview()
   const el=document.createElement('section'),actor=me
   const data=inviteView={el,deck,k,direct}
   deck.inert=true
   el.className='invPreview'
   el.tabIndex=-1;el.dataset.wallpaper='default'
   el.setAttribute('aria-label','Просмотр группы «'+invite.name+'»')
   const header=ib('invBack',direct?'К чатам':'К приглашениям','ChevronLeft','glass invReturn',23)+
     '<div class="invTitle glass"><strong class="ell">'+esc(invite.name)+'</strong><small>Предпросмотр</small></div>'+
     '<div class="glass invPhoto">'+face({type:'group',name:invite.name},38)+'</div>'
   el.innerHTML='<div class="paper"></div><header class="previewHead">'+header+'</header><div class="scroll previewLog">'+empty('Загружаем сообщения…','MessagesSquare')+'</div><div class="invDecision" hidden></div>'
   $('.invStage').append(el)
   stopTrack()
   el.focus({preventScroll:true})
   if(!direct)motion(el,[{transform:'translateX(100%)'},{transform:'none'}],305)
   const log=$('.previewLog',el),bar=$('.invDecision',el)
   data.follow=true
   log.onscroll=()=>{data.follow=log.scrollHeight-log.scrollTop-log.clientHeight<48}
   data.snap=()=>{if(data.follow)log.scrollTop=log.scrollHeight}
   let last=''
   async function load(){
     if(inviteView!==data||destroyed||me!==actor)return
     if(document.hidden||busy){data.timer=setTimeout(load,1100);return}
     try{
       const ctx=await service.act({op:'previewInvite',room:k})
       if(inviteView!==data||destroyed||me!==actor||ctx.room!==k||!db.invites.some(t=>t.id===k))return
       const sig=JSON.stringify(ctx)
       if(sig!==last){
         const follow=!last||log.scrollHeight-log.scrollTop-log.clientHeight<48
         const y=log.scrollTop
         $('.previewHead strong',el).textContent=ctx.name
         $('.previewHead small',el).textContent=members(ctx.members)
         $('.invPhoto',el).innerHTML=face({type:'group',name:ctx.name},38)
         log.innerHTML=invitationMessages({messages:ctx.messages,get,ava,icon,day,now,esc,type,duration,empty})
         const inviter=get(ctx.from)
         if(!last){
           bar.innerHTML='<div class="invTray"><div class="invBy"></div><div class="invChoices">'+
             btn('decline:'+k,'Отклонить','Отклонить','quiet')+btn('accept:'+k,'Вступить','Вступить','primary')+'</div></div>'
           bar.hidden=false
         }
         $('.invBy',bar).innerHTML=ava(inviter,23)+'<span class="ell">Приглашает <bdi>'+esc(inviter.name)+'</bdi></span>'
         log.scrollTop=follow?log.scrollHeight:y
         last=sig
       }
       data.timer=setTimeout(load,5000)
     }catch(e){
       if(inviteView!==data)return
       if([401,403,404].includes(e.status)){
         if(direct)closeOverlay();else endPreview()
         await refresh(true);announce('Приглашение больше недоступно');return
       }
       bar.hidden=true;last=''
       log.innerHTML=empty('Не удалось показать сообщения','MessagesSquare')+btn('previewInvite:'+k,'Повторить','Повторить','glass previewRetry')
     }
   }
   await load()
 }
 function fitInvites(){
   const split=$('.inbox').clientWidth<root.clientWidth
   $('.inbox').inert=$('.hubDock').inert=!split
   inviteView?.snap()
 }
 function invites(){
   const html=invitationList({invites:db.invites,btn,icon,esc,face,get,empty})
   const deck=modal==='invites'&&$('.invDeck')
   if(!deck){
     if(!db.invites.length||rec?.active()||editing||fileDraft)return
     gestures.reset();rails.close();groupProfile.release();presence.idle()
     const stage=$('.overlay'),single=db.invites.length===1
     modal='invites';stage.hidden=false;stage.className='overlay invStage'
     fitInvites()
     stage.innerHTML='<section class="invQueue" tabindex="-1" aria-label="Приглашения"'+(single?' hidden':'')+'>'+
       (single?'':'<div class="invQueueTop">'+ib('queueBack','К чатам','ChevronLeft','glass',23)+'<h2>Приглашения</h2></div>')+html+'</section>'
     $('main').inert=true
     motion(stage,[{transform:'translateX(100%)'},{transform:'none'}],305)
     if(single)return previewInvite(db.invites[0].id,true)
     $('.invQueue').focus({preventScroll:true})
     return
   }
   if(inviteView&&!db.invites.some(x=>x.id===inviteView.k)){
     if(inviteView.direct){closeOverlay();return}
     endPreview()
   }
   if(!db.invites.length){closeOverlay();return}
   // Preserve the page, scroll position and keyboard focus while the queue changes.
   const y=deck.scrollTop,previous=new Map()
   const focused=focusedNode(),focusCard=focused?.closest('.invCard')
   const index=Array.from(deck.children).indexOf(focusCard)
   for(const card of deck.children)previous.set(card.dataset.invId,card.getBoundingClientRect().top)
   const template=document.createElement('template')
   template.innerHTML=html
   deck.replaceChildren(...template.content.firstElementChild.children)
   deck.scrollTop=y
   for(const card of deck.children){
      const old=previous.get(card.dataset.invId)
      if(old==null)continue
      const delta=old-card.getBoundingClientRect().top
      if(Math.abs(delta)>1)motion(card,[{transform:'translateY('+delta+'px)'},{transform:'none'}],245)
   }
   if(index>=0){
     const next=Array.from(deck.children).find(c=>c.dataset.invId===focusCard.dataset.invId)||deck.children[Math.min(index,deck.children.length-1)]
     next.focus({preventScroll:true})
   }
 }
 function info(origin){
   const r=room();if(!r||rec?.active())return
   if(!group(r)){openPerson(peer(r).id,true,origin);return}
   presence.idle();closeAttach();gestures.reset()
   groupProfile.open(origin)
 }
 function confirm(label,action,text='Подтвердить',note='',groupPage=false){
   dialog('confirm',label,`${note?'<p>'+esc(note)+'</p>':''}<div class="choices">${btn('close','Отмена','Отмена','quiet')}${btn(action,text,text,'quiet danger')}</div>`,true,groupPage)
 }

 async function heart(mid){
   const m=msg(mid),gen=sceneGeneration
   if(threadSearch.active()||!m||m.deleted||marked.size||rec?.active()||busy||sending||modal)return
   if(!m.reactions?.['❤️']?.includes(me)){
     await act('react',{id:mid,emoji:'❤️',active:true})
   }
   if(destroyed||sceneGeneration!==gen||reduced())return
   const target=$('[data-mid="'+mid+'"] .react.mine[aria-label="❤️"]')
   if(!target)return
   target.animate([{transform:'scale(.72)'},{transform:'scale(1.19)',offset:.42},{transform:'scale(1)'}],{duration:340,easing:'ease-out'})
   const spark=document.createElement('span')
   spark.className='likePop';spark.setAttribute('aria-hidden','true')
   target.append(spark)
   spark.animate([{opacity:0,transform:'translateY(4px) scale(.5)'},{opacity:1,transform:'translateY(-13px) scale(1.13) rotate(-8deg)',offset:.35},{opacity:0,transform:'translateY(-32px) scale(.8)'}],{duration:510,easing:'ease-out'}).finished.then(()=>spark.remove(),()=>spark.remove())
 }
 function respond(mid){
   if(!msg(mid)||msg(mid).deleted||rec?.active()||sending||marked.size)return
   if(editing)cancelReference()
   const down=gap()<48
   reply=mid;nonce='';renderRef();remember();$('.entry').focus({preventScroll:true})
   if(down)bottom()
   haptic()
 }
 function cancelReference(part){
   if(sending)return
   if(part==='file')fileDraft=null
   else if(editing){
     const saved=storage.get(id)
     $('.entry').value=saved?.text||'';editing=null;reply=saved?.reply||null
   }else if(reply)reply=null
   else fileDraft=null
   nonce='';fit();renderRef();remember()
 }
 function lastSeen(u){
   if(u.online)return 'в сети'
   if(!u.lastSeen)return ''
   const mins=Math.max(0,Math.floor((Date.now()-u.lastSeen)/60000))
   if(!mins)return 'был(а) только что'
   if(mins<60)return 'был(а) '+mins+' мин назад'
   return 'был(а) '+day(u.lastSeen).toLowerCase()+' в '+now(u.lastSeen)
 }
 function activity(r,compact=false){
   const list=Object.entries(r.activity||{}).filter(([u,v])=>u!==me&&r.members.includes(u)&&['recording','typing'].includes(v))
   if(!list.length)return ''
   const record=list.some(([,v])=>v==='recording')
   const current=list.filter(([,v])=>v===(record?'recording':'typing'))
   let name=''
   if(group(r)){
     name=esc(get(current[0][0]).name)
     if(current.length===2)name+=' и '+esc(get(current[1][0]).name)
     if(current.length>2)name+=' и ещё '+(current.length-1)
     name+=' '
   }
   const plural=current.length>1
   const verb=record?(plural?'записывают':'записывает'):(plural?'печатают':'печатает')
   const text=verb+(record&&!compact?' голосовое':'')+'…'
   const bars='<u></u>'.repeat(record?5:3)
   const author=name&&compact?'<span class="ell liveAuthor">'+name+'</span>':name
   return `<span class="live ${record?'recLive':'typeLive'}"><i aria-hidden="true">${bars}</i><span class="ell">${author}${text}</span></span>`
 }
 function subtitle(r){
    const live=activity(r,true)
    if(live)return live
    if(!group(r))return peer(r).online?'<span class="onlineText">в сети</span>':esc(lastSeen(peer(r))||role(peer(r)))
    const count=r.members.filter(u=>get(u).online).length
    return sub(r)+(count?' · в сети '+count:'')
 }
 function syncLive(){
   const r=room(),el=$('header .who')
   if(r&&el){
     const html=subtitle(r)
     if(el.dataset.status!==html){el.dataset.status=html;el.innerHTML=html;motion(el,[{opacity:.28},{opacity:1}],160)}
   }
   groupProfile?.update()
 }
 function syncUI(){
   syncLive();renderPins();renderPick()
   if(modal==='forward'&&(copyIds.some(i=>!msg(i)||msg(i).deleted)||[...targets].some(r=>!db.rooms.some(x=>x.id===r))))closeOverlay()
 }

 const pinned=r=>r?.pins||[]
 const isPinned=mid=>pinned(room()).some(p=>p.id===mid)
 const marked=new Set()
 let targets=new Set(),copyIds=[],copyToken='',paletteOpen=false
 const glide='cubic-bezier(.16,.85,.25,1)'
 function motion(el,frames,duration=265,extra={}){
   if(el&&!reduced())return el.animate(frames,{duration,easing:glide,...extra})
 }
 function pulseReaction(mid,emoji){
   const el=$$('[data-mid="'+mid+'"] .react.mine').find(n=>n.getAttribute('aria-label')===emoji)
   motion(el,[{transform:'scale(.64)'},{transform:'scale(1.13)',offset:.52},{transform:'scale(1)'}],340)
 }
 function renderPins(){
   const bar=$('.pinBar'),pins=pinned(room()),p=pins[0]
   if(!bar)return
   const html=p?btn('jump:'+p.id,'Перейти к закреплённому сообщению',`<i></i><span class="col"><b>Закреплённое сообщение</b>${ell(summary(p))}</span>`,'pinJump')+
    btn('pins','Все закреплённые сообщения',(pins.length>1?pins.length:'')+icon('Pin',18),'pinList'):''
   if(bar.dataset.cache===html)return
   const down=gap()<48
   bar.dataset.cache=html;bar.innerHTML=html;bar.hidden=!p
   if(p){
     motion(bar,[{opacity:0,transform:'translateY(-7px) scale(.989)'},{opacity:1,transform:'none'}])
     motion($('.pinList svg',bar),[{transform:'rotate(-28deg) scale(.5)'},{transform:'rotate(12deg) scale(1.13)',offset:.65},{transform:'none'}],395)
   }
   if(down)bottom()
 }
 function pinsDialog(){
   if(!pinned(room()).length)return closeOverlay()
   const items=pinned(room()).map(p=>`<div class="pinnedItem">${btn('jump:'+p.id,'К сообщению '+get(p.author).name,
     '<span class="col"><strong>'+esc(get(p.author).name)+'</strong>'+ell(summary(p))+'</span>','pinJump')}${ib('unpin:'+p.id,'Открепить','PinOff','quiet',19)}</div>`).join('')
   dialog('pins','Закреплённые','<div class="scroll">'+items+'</div>')
 }
 function togglePick(mid){
   if(busy||sending||rec?.active()||!msg(mid)||msg(mid).deleted)return
   if(marked.has(mid))marked.delete(mid)
   else if(marked.size<20)marked.add(mid)
   else return announce('Можно выбрать до 20 сообщений')
   haptic();renderPick()
 }
 function renderPick(){
   const main=$('main'),tray=$('.batch'),head=$('.batchHead')
   if(!tray||!head)return
   for(const k of marked)if(!msg(k)||msg(k).deleted)marked.delete(k)
   const active=!!marked.size
   if(!active&&!main.classList.contains('selecting'))return
   const entering=active&&!main.classList.contains('selecting')
   const follow=gap()<48
   if(entering){
     closeAttach();$('.entry').blur();stopTrack();presence.idle()
     head.innerHTML=btn('clearHistory','Очистить историю у себя','Очистить','glass')+
       '<strong class="glass" aria-live="polite"></strong>'+btn('cancelPick','Снять выделение','Отмена','glass')
     const share='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V2.5M7.9 6.6 12 2.5l4.1 4.1M7 10H5.5a2 2 0 0 0-2 2v7.5a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2V12a2 2 0 0 0-2-2H17"/></svg>'
     tray.innerHTML=ib('eraseMany','Удалить выбранные','Trash2','glass',22)+
       btn('shareMany','Поделиться выбранными',share,'ic glass')+ib('forwardMany','Переслать выбранные','Forward','glass',24)
   }
   main.classList.toggle('selecting',active)
   for(const row of $$('.feed .line')){
     const id=+row.dataset.mid,chosen=marked.has(id)
     row.classList.toggle('isPicked',chosen)
     let button=$('.pickMark',row)
     if(!active){button?.remove();$('.bub',row).inert=false;continue}
     $('.bub',row).inert=true
     if(!button){
       row.insertAdjacentHTML('beforeend',btn('pick:'+id,'Выбрать сообщение','<i>'+icon('Check',14)+'</i>','pickMark'))
       button=$('.pickMark',row)
     }
     button.setAttribute('aria-pressed',String(chosen))
   }
   head.hidden=tray.hidden=!active
   if(!active){tray.replaceChildren();head.replaceChildren();fit();if(follow)bottom();return}
   const mine=[...marked].every(k=>msg(k)?.author===me)
   const hasFolder=[...marked].some(k=>msg(k)?.folder)
   for(const b of $$('[data-action=forwardMany],[data-action=shareMany]',tray))b.disabled=hasFolder
   const erase=$('[data-action="eraseMany"]',tray)
   erase.disabled=!mine
   erase.setAttribute('aria-label',mine?'Удалить выбранные':'Можно удалить только свои сообщения')
   const count=$('strong',head),label='Выбрано · '+marked.size
   if(count.textContent!==label){
     count.textContent=label
     if(!entering)motion(count,[{transform:'scale(.96)'},{transform:'scale(1.02)'},{transform:'none'}],190)
   }
   if(entering&&follow)bottom()
 }
 function clearPick(){marked.clear();renderPick()}
 function askClearHistory(){
   if(!room()||!marked.size||modal)return
   const before=messages(room()).at(-1)?.id
   if(before)confirm('Очистить историю?', 'clearHistoryConfirm:'+before, 'Очистить',
     'Вся история этого чата исчезнет только у вас. У остальных участников сообщения останутся.')
 }
 async function clearHistory(before){
   if(!room()||!marked.size||modal!=='confirm'||!Number.isSafeInteger(before)||before<=0||
      !$('.overlay [data-action="clearHistoryConfirm:'+before+'"]'))return
   const rid=id,actor=me,gen=sceneGeneration
   const draft=editing?storage.get(id)?.text||'':$('.entry').value,file=fileDraft
   await act('clearHistory',{before})
   // A changed history floor remounts this room. Keep unsent content, never a cleared quote.
   if(destroyed||id!==rid||me!==actor||!room()||sceneGeneration>gen+1||!(room().since?.[me]>=before))return
   if(!$('.entry').value||editing)$('.entry').value=draft
   if(!fileDraft)fileDraft=file
   editing=null;reply=null;nonce='';clearPick();renderRef();fit();remember()
   announce('История очищена только у вас')
 }
 const externalSharing = true;
 async function shareSelected(copy=false){
   if(!room()||!marked.size)return
   const gen=sceneGeneration,items=messages(room()).filter(m=>marked.has(m.id)&&!m.deleted)
   if(items.length!==marked.size)return
   const valid=()=>!destroyed&&gen===sceneGeneration&&items.length===marked.size&&items.every(m=>{
     const next=msg(m.id)
     return marked.has(m.id)&&next&&!next.deleted&&next.text===m.text&&next.file?.id===m.file?.id
   })
   const text=items.map(m=>m.text).filter(Boolean).join(String.fromCharCode(10,10))
   const files=items.map(m=>m.file).filter(Boolean)
   const fallback=()=>{
     if(!valid())return
     if(!text)return announce('Используйте «Переслать», чтобы отправить сообщения в другой чат')
     confirm('Скопировать текст?', 'copySelected', 'Скопировать',files.length?
       'Системная отправка недоступна. Скопируется только текст, без вложений.':'Текст выбранных сообщений попадёт в буфер обмена.')
   }
   if(copy){
     if(modal!=='confirm'||!text||!$('.overlay [data-action="copySelected"]'))return
     try{await copyOut(text)}catch{return announce('Не удалось скопировать текст')}
     if(valid()){closeOverlay();clearPick();announce('Текст скопирован')}
     return
   }
   if(!navigator.share)return fallback()
   const data=text?{text}:{}
   try{
     if(files.length){
       if(!navigator.canShare)return fallback()
       data.files=[]
       for(const f of files){
         let b=await service.blob(f)
         if(!valid())return
         if(typeof b==='string')b=Uint8Array.from(atob(b.split(',')[1]),x=>x.charCodeAt(0))
         data.files.push(new File([b],f.name,{type:f.mime||b.type||'application/octet-stream'}))
       }
     }
     if(navigator.canShare&&!navigator.canShare(data))return fallback()
     await navigator.share(data)
     if(valid())clearPick()
   }catch(e){if(e.name!=='AbortError')fallback()}
 }
 function showForward(ids){
   if(!ids.length||ids.some(i=>!msg(i)||msg(i).deleted))return
   targets.clear();copyIds=[...ids].sort((a,b)=>a-b);copyToken=uid()
   const text=ids.length===1?summary(msg(copyIds[0])):'Выбрано сообщений · '+ids.length
   dialog('forward','Переслать',`<div class="sourceLine">${icon('Forward',16)}${ell(text)}</div>
     <label class="find">${icon('Search',18)}<input type="search" aria-label="Поиск получателей" placeholder="Чаты и группы" maxlength="80"></label>
     <div class="scroll targets"></div><div class="pickerFoot">${btn('forwardSend','Подтвердить пересылку','Переслать','primary')}</div>`)
   $('.panel .find input').oninput=renderDest
   renderDest()
 }
 function renderDest(){
   const term=$('.panel .find input').value
   const choices=[...db.rooms].filter(r=>match(title(r),term)).sort((a,b)=>Number(a.id===id)-Number(b.id===id))
   $('.targets').innerHTML=choices.map(r=>btn('dest:'+r.id,title(r),face(r,39)+`<span class="col"><strong class="ell">${esc(title(r))}</strong><small class="ell">${esc(r.id===id?'Этот чат':sub(r))}</small></span><i class="select ${targets.has(r.id)?'chosen':''}">${icon('Check',15)}</i>`,'person','aria-pressed="'+targets.has(r.id)+'"')).join('')||empty('Чатов не найдено','Search')
   syncDest()
 }
 function syncDest(){
   const b=$('.pickerFoot button')
   b.disabled=!targets.size;b.textContent='Переслать'+(targets.size?' · '+targets.size:'')
   for(const node of $$('.targets button')){
     const selected=targets.has(node.dataset.action.slice(5))
     node.setAttribute('aria-pressed',String(selected));$('.select',node).classList.toggle('chosen',selected)
   }
 }
 async function forward(){
   const to=[...targets],gen=sceneGeneration
   if(!to.length||!copyIds.length)return
   const dest=to.length===1?to[0]:null
   if(dest&&dest!==id&&(rec?.active()||fileDraft||editing))return announce('Сначала завершите запись или отправку сообщения')
   const before=db.rooms.find(r=>r.id===dest)?.messages.at(-1)?.id||0
   const button=$('.pickerFoot button')
   clearTimeout(notimer);$('.note').hidden=true
   button.disabled=true;button.textContent='Отправляем…'
   try{
     const res=await act('forward',{ids:copyIds,to,nonce:copyToken})
     if(!res||gen!==sceneGeneration||destroyed||modal!=='forward')return
     // The response identifies the source. Navigate to the confirmed recipient in the refreshed snapshot.
     const target=db.rooms.find(r=>r.id===dest&&!r.hidden)
     if(!target){
       closeOverlay();clearPick()
       return announce(dest?'Переслано':'Переслано в чаты · '+to.length)
     }
     if(dest===id){closeOverlay();clearPick();bottom();readLast()}
     else showRoom(dest)
     const copy=target.messages.filter(m=>m.id>before&&m.author===me&&m.forwarded&&!m.deleted).at(-1)
     const row=copy&&$('.feed [data-mid="'+copy.id+'"]')
     if(row){
       const feed=$('.feed'),box=feed.getBoundingClientRect(),item=row.getBoundingClientRect()
       if(item.top<box.top&&item.bottom<box.bottom)feed.scrollTop+=item.bottom-box.bottom+8
       motion($('.bub',row),[{transform:'translateY(8px)'},{transform:'none'}],230)
     }
   }finally{if(modal==='forward')syncDest()}
 }
 async function erase(ids,bulk=false){
   const gen=sceneGeneration
   if(!ids.length||!ids.every(mid=>msg(mid)?.author===me))return
   const snapshot=dissolve.capture($('.feed'),ids)
   const result=await act(bulk?'deleteMany':'delete',bulk?{ids}:{id:ids[0]})
   if(result?.ok===false||destroyed||gen!==sceneGeneration||ids.some(mid=>{const m=msg(mid);return m&&!m.deleted}))return
   clearPick();dissolve.play(snapshot)
 }
 function palette(mid){
   const m=msg(mid),box=$('.emoji'),all=['❤️','🙈','🙊','🤝','🔥','😘','👍','😂','👏','🙏','🥰','👀','🎉','😮','😢','💯','✅','👌','🤔','😁','🤩','⚡','💪','🫡','🚀','🤣','💔','🤗','😎','✨','😴','💋']
   const columns=Math.max(5,Math.min(8,Math.floor((box.clientWidth-8)/42)))
   const list=all.slice(0,paletteOpen?columns*Math.ceil(24/columns)-1:columns-1)
   box.style.setProperty('--cols',columns)
   box.innerHTML=list.map(e=>btn('react:'+mid+':'+e,e,'<span>'+e+'</span>',m.reactions?.[e]?.includes(me)?'picked':'' )).join('')+
    ib('palette',paletteOpen?'Свернуть реакции':'Ещё реакции',paletteOpen?'ChevronUp':'ChevronDown','moreEmoji',16)
   box.classList.toggle('expanded',paletteOpen)
   if(paletteOpen)box.prepend(box.lastElementChild)
   $$('.emoji button').forEach((el,i)=>motion(el,[{opacity:0,transform:'translateY(4px) scale(.56)'},{opacity:1,transform:'translateY(-2px) scale(1.13)',offset:.66},{opacity:1,transform:'none'}],235,{delay:Math.min(i*17,145),fill:'backwards'}))
 }
 // A cloned <video> starts without decoded frames. Freeze the original decoder
 // and draw its square cover crop once, keeping scroll position and seek state.
 function liftRound(key,lift){
   const v=$('video',key),frame=document.createElement('canvas')
   lift.classList.add('roundLift')
   lift.append(frame)
   const draw=()=>{
     const size=Math.min(v.videoWidth,v.videoHeight)
     if(!size||!frame.isConnected)return
     frame.width=frame.height=Math.min(size,640)
     frame.getContext('2d').drawImage(v,(v.videoWidth-size)/2,(v.videoHeight-size)/2,size,size,0,0,frame.width,frame.height)
   }
   roundLift={key,draw,resume:!v.paused,preload:v.preload}
   v.pause()
   if(v.readyState>=2)draw()
   else{
     // Metadata-only previews (including data saver) may still need a frame.
     v.addEventListener('loadeddata',draw,{once:true})
     v.preload='auto'
     if(!v.src)getUrl(msg(key.dataset.note).file).then(url=>{
       if(frame.isConnected&&!v.src)v.src=url
     }).catch(()=>{if(frame.isConnected)announce('Не удалось загрузить видеосообщение')})
   }
 }
 function releaseRoundLift(resume){
   if(!roundLift)return
   const {key,draw,resume:wasPlaying,preload}=roundLift,v=$('video',key)
   roundLift=null
   v.removeEventListener('loadeddata',draw)
   if(v.preload!==preload)v.preload=preload
   if(!resume||!wasPlaying||!key.isConnected||document.hidden||destroyed||rec?.active()||host.isCallActive?.())return
   if(v.muted?key.hasAttribute('data-visible')&&!reduced():playingRound===key)v.play().catch(()=>{})
 }
 function moveRoundLift(node,from,to,ms){
   if(!from.width||!to.width)return
   const dx=(from.left+from.right-to.left-to.right)/2,dy=(from.top+from.bottom-to.top-to.bottom)/2
   motion(node,[{transform:'translate('+dx+'px,'+dy+'px) scale('+from.width/to.width+')'},{transform:'none'}],ms)
 }
 function anchorMenu(bub,initial=false){
   const layer=$('.overlay'),context=$('.context'),b=(roundLift?.key||bub).getBoundingClientRect(),s=layer.getBoundingClientRect()
   const right=context.classList.contains('right'),opt=$('.opt'),lift=$('.lifted')
   const edge=getComputedStyle(layer),side0=parseFloat(edge.paddingLeft)||0
   const above=Math.max(0,parseFloat(edge.paddingTop)-side0),below=Math.max(0,parseFloat(edge.paddingBottom)-side0)
   const h=s.height,w=s.width
   const side=h<475&&w>=550&&!(roundLift&&paletteOpen)
   context.classList.toggle('side',side)
   context.style.width=Math.min(w-24,side?610:Math.max(352,b.width))+'px'
   opt.hidden=paletteOpen
   palette(menuId)
   const e=$('.emoji')
   if(roundLift){
     // Preserve the entire circle. On short screens the action list can scroll.
     const stacked=!side&&!paletteOpen
     const space=h-24-e.offsetHeight-(stacked?20:10)
     const menu=stacked?Math.min(opt.scrollHeight,Math.max(48,space-120)):0
     lift.style.width=Math.max(0,Math.floor(Math.min(b.width,space-menu)))+'px'
   }else{
     const roomForLift=h-above-below-42-e.offsetHeight-(side||paletteOpen?0:Math.min(opt.scrollHeight,(h-above-below)*.61))
     lift.style.maxHeight=Math.min(188,Math.max(58,roomForLift))+'px'
     lift.classList.toggle('truncated',lift.scrollHeight>lift.clientHeight+1)
   }
   const x=(right?b.right-context.offsetWidth:b.left)-s.left
   const y=b.top-s.top-lift.offsetTop
   context.style.left=Math.max(12,Math.min(w-context.offsetWidth-12,x))+'px'
   context.style.top=Math.max(10+above,Math.min(h-below-context.offsetHeight-10,y))+'px'
   if(!initial){
     motion(e,[{transform:'scaleY(.9)'},{transform:'scaleY(1)'}],220)
     $('.moreEmoji').focus({preventScroll:true})
     return
   }
   const end=lift.getBoundingClientRect()
   const dx=right?b.right-end.right:b.left-end.left
   const dy=b.top-end.top
   if(roundLift)moveRoundLift(lift,b,end,305)
   else motion(lift,[{transform:'translate3d('+dx+'px,'+dy+'px,0)'},{transform:'none'}],305)
   motion(e,[{transform:'translateY(12px) scale(.74)',opacity:0},{transform:'translateY(-2px) scale(1.015)',opacity:1,offset:.7},{transform:'none',opacity:1}],330)
   motion(opt,[{transform:'translateY(-12px) scale(.78)',opacity:0},{transform:'none',opacity:1}],290,{delay:35,fill:'backwards'})
   $$('.opt button').forEach((el,i)=>motion(el,[{transform:'translateY(-4px)',opacity:0},{transform:'none',opacity:1}],180,{delay:62+17*i,fill:'backwards'}))
 }
 function options(mid){
   const m=msg(mid),bub=$('[data-mid="'+mid+'"] .bub')
   if(threadSearch.active()||modal||marked.size||busy||!bub||!m||m.deleted||rec?.active()||sending)return
   gestures.reset();menuId=mid;paletteOpen=false;haptic()
   const choices=[['respond','Reply','Ответить']]
   if(!m.folder&&(m.text||m.file?.transcript))choices.push(['copy','Copy','Скопировать'])
   if(!m.folder&&m.author===me&&m.text)choices.push(['edit','Pencil','Изменить'])
   choices.push(isPinned(mid)?['unpin','PinOff','Открепить']:['pin','Pin','Закрепить'])
   if(!m.folder)choices.push(['forward','Forward','Переслать'])
   if(m.file)choices.push(['save','Download','Сохранить'])
   if(m.author===me)choices.push(['delete','Trash2','Удалить'])
   choices.push(['pick','CircleCheck','Выбрать'])
   const layer=$('.overlay');modal='options';layer.hidden=false;layer.className='overlay anchored'
   layer.innerHTML=`<section class="context ${m.author===me?'right':''}" role="dialog" aria-modal="true" aria-label="Действия с сообщением">
    <div class="emoji glass scroll"></div><div class="lifted tail ${m.author===me?'self':''}" inert></div>
    <div class="opt glass scroll">${choices.map(([act,ic,text])=>btn(act+':'+mid,text,icon(ic,20)+text,act==='delete'?'danger':act==='pick'?'pickAction':'')).join('')}</div></section>`
   const note=$('.roundNote',bub),lift=$('.lifted')
   if(note)liftRound(note,lift)
   else{
     const twin=bub.cloneNode(true)
     $('.bubbleActions',twin)?.remove()
     for(const el of $$('[data-action],input,img',twin)){
       el.removeAttribute('data-action');el.removeAttribute('data-seek');el.removeAttribute('data-img')
     }
     twin.style.width=bub.offsetWidth+'px'
     lift.append(twin)
   }
   bub.closest('.line').classList.add('menuSource')
   anchorMenu(bub,true)
   $('.inbox').inert=true;$('main').inert=true;$('.hubPane').inert=true;$('.hubDock').inert=true
   $('.opt button').focus({preventScroll:true})
 }

 async function refresh(force=false,restoreCount=0){
   const seq=++sequence, prev=me,wasInside=!!id
   if(destroyed)return
   let state
   try{state=await service.state(force)}
   catch(error){
     // Only a denial of the entire session snapshot revokes this mount. A revoked
     // individual room, file or invitation must not sign the employee out.
     if(!destroyed&&seq===sequence&&(error.status===401||error.status===403)){
       teardown()
       host.onDenied?.(error)
     }
     throw error
   }
   if(!state||seq!==sequence||destroyed)return
   if(prev&&prev!==state.me){folders.reset();themes.close();profile.release();callProfile.release();hub.reset();release();closeOverlay();storage.clear();history.clear();openTexts.clear();marks.clear();limit.clear();id=null;setFilter('',false)}
   const recent=room(),before=recent?headerKey(recent):'',oldInv=db?.invites
   // Reacting in an earlier page invalidates the server archive version.
   // Re-read that window with current permissions instead of jumping to the last 100.
   let archived=null
   const nextRoom=state.rooms.find(r=>r.id===recent?.id)
   if(restoreCount&&recent&&nextRoom&&prev===state.me&&recent.since?.[prev]===nextRoom.since?.[prev]){
     let cursor=nextRoom.messages[0]?.id
     archived=[]
     try{
       for(let count=0;cursor&&count<restoreCount;count+=100){
         const page=await service.history(nextRoom.id,cursor)
         if(seq!==sequence||destroyed)return
         if(!page.length||page[0].id>=cursor)break
         archived.unshift(...page)
         if(page.length<100)break
         cursor=page[0].id
       }
     }catch(err){
       if(seq!==sequence||destroyed)return
       archived=null
       if(err.status===403||err.status===404)return refresh(true)
       fail(err)
     }
   }
   for(const next of state.rooms){
     const old=db?.rooms.find(x=>x.id===next.id)
     if(!old||old.historyRev!==next.historyRev||next.messages.length>=100&&old.messages[0]?.id!==next.messages[0]?.id){
       history.delete(next.id);limit.delete(next.id)
     }
   }
   if(archived&&nextRoom.id===id)history.set(id,archived)
   let reset=false
   for(const old of db?.rooms||[]){
      const next=state.rooms.find(r=>r.id===old.id)
      if(!next||old.since?.[prev]!==next.since?.[prev]){
        storage.delete(old.id);history.delete(old.id);limit.delete(old.id);marks.delete(old.id)
        if(old.id===id)reset=true
      }
   }
   db=state;me=db.me;validatePlayback()
   host.onIdentity?.(get(me))
   themes.valid();themes.refresh()
   if(profile.active())profile.update()
   callProfile.update()
   if(reset){const was=id;id=null;sending=false;closeOverlay();showRoom(db.rooms.some(r=>r.id===was)?was:null,null,false);return}
   for(const k of history.keys())if(!db.rooms.some(r=>r.id===k))history.delete(k)
   if(id&&!room()){sending=false;storage.delete(id);id=null;closeOverlay();showRoom(null);return}
   if(!loaded||prev!==me){setFilter('',false);clearTimeout(notimer);$('.note').hidden=true;archived=false;$('.inbox').classList.remove('archived');$('.inboxTitle').textContent='Чаты';const reopen=loaded&&wasInside&&service.demo;loaded=true;resetPages();setEditRooms(false);showRoom(reopen?(db.rooms.find(t=>!group(t)&&t.members.includes('u3')&&t.members.includes('u2'))?.id||db.rooms[0]?.id):null);return}
   const r=room()
   if(r){
    if(before!==headerKey(r)){
      $('header').innerHTML=chatTop(r)
      if(groupProfile.editing()&&r.owner!==me&&['add','rename'].includes(modal))closeOverlay()
      if(modal==='add'){
        selected=new Set([...selected].filter(u=>!r.members.includes(u)&&!r.pending.includes(u)))
        pickRows()
      }
    }
    const ids=new Set(messages(r).map(m=>m.file?.id).filter(Boolean))
    for(const [key,url] of blobUrls)if(!ids.has(key)){URL.revokeObjectURL(url);blobUrls.delete(key);waveCache.delete(key);if(modal==='media')closeOverlay()}
    if(menuId&&(!msg(menuId)||msg(menuId).deleted))closeOverlay()
    paint();renderRef();syncUI()
   }
   refreshList()
   if(modal==='invites'&&JSON.stringify(oldInv)!==JSON.stringify(db.invites))invites()
 }
 // Combine bursts of events. A host notification must never supersede the
 // post-action snapshot while a send, forward or history request owns the UI.
 let polling=false,pendingSync=false,starting=true
 function syncPending(){
   if(pendingSync&&!starting&&!polling&&!busy&&!sending&&!destroyed)poll()
 }
 async function poll(){
   if(starting||polling||busy||sending||destroyed||document.hidden&&!pendingSync)return
   const force=pendingSync
   pendingSync=false;polling=true
   try{
     await refresh(force)
     if(!destroyed){root.classList.remove('offline');if(db)presence.start()}
   }catch(e){
     if(destroyed)return
     if(!root.classList.contains('offline'))fail(e)
     root.classList.add('offline')
   }finally{polling=false;syncPending()}
 }
 async function submit(){
  const input=$('.entry'),text=input?.value.trim()
  if(destroyed||!input||(!text&&!fileDraft)||sending||busy||!room())return
  const draft=fileDraft,rid=id,editId=editing,actor=me,gen=sceneGeneration
  nonce=nonce||uid()
  presence.idle();sending=true;input.readOnly=true;$('.compose').classList.add('sending');fit()
  try{
    if(draft&&!draft.remote)draft.remote=await service.upload(id,draft.file,draft.voice,draft.duration,draft.round)
    if(destroyed||gen!==sceneGeneration||actor!==me||id!==rid)return
    await service.act(editId?{op:'edit',room:rid,id:editId,text}:{op:'send',room:rid,text,nonce,reply,file:draft?.remote?.id,attachment:draft?.remote})
    if(rid!==id||destroyed||actor!==me||gen!==sceneGeneration)return
    input.value=editId?storage.get(rid)?.text||'':''
    nonce='';reply=null;editing=null;fileDraft=null;storage.delete(rid);renderRef()
    if(editId)history.delete(rid)
    haptic();await refresh(true);if(!editId&&!destroyed&&gen===sceneGeneration)bottom()
  }catch(e){if(e.status===409&&draft)draft.remote=null;fail(e)}
  finally{if(!destroyed&&gen===sceneGeneration){sending=false;input.readOnly=false;$('.compose')?.classList.remove('sending');fit()}syncPending()}
 }
 async function act(op,extra={},after){
   if(busy||sending)return
   busy=true
   const actor=me,gen=sceneGeneration
   try{
    const res=await service.act({op,room:id,...extra})
    if(destroyed||gen!==sceneGeneration||actor!==me)return
    if(op==='forward'){
      // Keep the picker over the source until the destination is ready.
      if(!res||res.ok===false)throw Error('Не удалось переслать сообщения')
    }else if(op!=='decline'||modal!=='invites')closeOverlay()
    haptic()
    const older=['delete','deleteMany','react'].includes(op)&&history.get(id)?.some(m=>m.id===extra.id||extra.ids?.includes(m.id))
    await refresh(true,older?history.get(id).length:0)
    if(destroyed||actor!==me||gen!==sceneGeneration)return
    if(after==='go')showRoom(res.room)
    return res
   }finally{busy=false;syncPending()}
 }
 async function nextPage(){
   if(!room()||busy)return
   busy=true;const rid=id,feed=$('.feed'),before=messages(room())[0]?.id
   try{
     const more=await service.history(rid,before)
     if(destroyed||id!==rid||!room())return
     if(more.length<100)limit.add(id)
     const h=feed.scrollHeight,top=feed.scrollTop
     history.set(id,[...more,...(history.get(id)||[])]);paint();feed.scrollTop=top+feed.scrollHeight-h
   }finally{busy=false;syncPending()}
 }
 async function media(mid,save){
   const m=msg(mid);if(!m?.file||rec?.active())return
   if(!save&&type(m.file)==='audio')return play(mid)
   const gen=sceneGeneration,f=m.file,rid=id,url=await getUrl(f)
   if(gen!==sceneGeneration||destroyed||!msg(mid)?.file)return
   if(save){
     await saveOut(url,f);return
   }
   const tag=type(f)==='image'?'img':type(f)
   if(!['img','video','audio'].includes(tag))return
   dialog('media',f.name,`<div class="preview"><${tag} controls playsinline src="${esc(url)}" ${tag==='img'?'alt="'+esc(f.name)+'"':''}>${tag==='img'?'':'</'+tag+'>'}</div>${btn('save:'+mid,'Сохранить',icon('Download',18)+'Сохранить','groupBtn')}`)
   if(tag==='video'){
     const v=$('.overlay .preview video'),current=playback.current()
     if(current?.room===rid&&current.id===m.id&&current.owned){
       if(url!==current.media.src&&url.startsWith('blob:'))URL.revokeObjectURL(url)
       playback.attach(current.media,v)
       current.media.controls=true
       blobUrls.set(f.id,current.media.src)
     }
     const video=$('.overlay .preview video')
     video.onplay=()=>{if(video.isConnected&&rid===id)playback.video(rid,m,video)}
   }
 }
 async function route(a,k,z,node){
   if(destroyed||busy||sending||leaving||!db)return
   const r=room(),m=msg(k)
   if(groupProfile.editing()&&node&&!node.closest('.gpEditor,.gpEditing'))closeOverlay()
   if(modal==='options'&&a!=='palette'&&a!=='copy')closeOverlay(a==='close'||a==='react')
   if(profile.active()&&(
     (hub.page()==='contacts'&&['newDirect','dm'].includes(a))||
     (node?.closest('.inbox')&&!['kind','clearFind','pickRoom','editRooms'].includes(a))
   ))profile.release()
   switch(a){
   case 'leaveSection':await exitTeam();break
   case 'palette':{
     paletteOpen=!paletteOpen
     const bub=$('[data-mid="'+menuId+'"] .bub')
     if(bub)anchorMenu(bub)
     haptic();break
   }
   case 'pins':pinsDialog();break
   case 'pin':case 'unpin':{
     const inList=modal==='pins'
     await act('pin',{id:+k,active:a==='pin'})
     if(inList&&pinned(room()).length)pinsDialog()
     break
   }
   case 'pick':togglePick(+k);break
   case 'cancelPick':clearPick();break
   case 'clearHistory':askClearHistory();break
   case 'clearHistoryConfirm':await clearHistory(+k);break
   case 'shareMany':await shareSelected();break
   case 'copySelected':await shareSelected(true);break
   case 'clearFile':cancelReference('file');break
   case 'forward':showForward([+k]);break
   case 'forwardMany':showForward([...marked]);break
   case 'dest':
    if(targets.has(k))targets.delete(k)
    else if(targets.size<10)targets.add(k)
    else return announce('Можно выбрать до 10 чатов')
    copyToken=uid();syncDest();haptic();break
   case 'forwardSend':await forward();break
   case 'eraseMany':
    if(marked.size&&[...marked].every(i=>msg(i)?.author===me))confirm('Удалить у всех?','eraseConfirm','Удалить','Выбрано сообщений · '+marked.size)
    break
   case 'eraseConfirm':await erase([...marked],true);break

   case 'tab':case 'directory':{
     openingHit=null;folders.close();themes.close();profile.release();callProfile.release()
     if(!loaded||!['calls','contacts','chats'].includes(a==='directory'?'contacts':k))return
     if(rec?.active()||fileDraft||editing)return announce('Сначала завершите запись или отправку сообщения')
     if(editRooms)setEditRooms(false)
     if(archived)folder(false)
     hub.change(a==='directory'?'contacts':k);break
   }
   case 'myAccount':
     callProfile.release();profile.release()
     accountDialog({dialog,db,me,get,esc,btn,icon,ava,root,act,announce,copyText});break
   case 'contact':openPerson(k,false,node);break
   case 'archiveMore':
     dialog('archiveActions','Архив',btn('archiveEdit','Выбрать чаты',icon('CircleCheck',20)+'Выбрать чаты','groupBtn')+
       btn('archiveRead','Прочитать все',icon('FolderRead',20)+'Прочитать все','groupBtn'))
     break
   case 'archiveRead':case 'archiveEdit':
     closeOverlay();setEditRooms(true)
     if(a==='archiveRead')await inboxTools.action('roomsRead')
     break
   case 'archiveHide':inboxTools.dismiss();break
   case 'archiveList':case 'archiveBack':folder(a==='archiveList');break
   case 'swipeRead':case 'swipeMute':case 'swipeArchive':case 'swipeDelete':{
     const target=db.rooms.find(t=>t.id===k&&!t.hidden)
     if(!target||modal||editRooms)return
     rails.close()
     if(k===id&&a!=='swipeMute'&&(rec?.active()||fileDraft||editing))return announce('Сначала завершите запись или отправку сообщения')
     if(a==='swipeRead'){
        const unread=!(target.manualUnread||unreadCount(target))
        if(id===k&&unread)showRoom(null)
        await act('markRoom',{room:k,unread})
     }else if(a==='swipeMute'){
        await act('muteRoom',{room:k,active:!target.muted})
     }else if(a==='swipeArchive'){
        if(id===k)showRoom(null)
        if(!await act('archiveRoom',{room:k,active:!target.archived}))return
        if(archived&&!db.rooms.some(r=>r.archived&&!r.hidden))folder(false)
        if(!target.archived)inboxTools.hideArchive()
        inboxTools.offerUndo([{room:k,before:target.messages.at(-1)?.id||0}],!!target.archived)
     }else{
        hideIntent={me,rid:k,before:target.messages.at(-1)?.id||0}
        confirm('Удалить чат «'+title(target)+'»?','hideRoom:'+k,'Удалить','История исчезнет только у вас. При новом сообщении чат вернётся.'+(group(target)?' Вы останетесь в группе.':''))
     }
     break
   }
   case 'hideRoom':{
     const intent=hideIntent
     if(modal!=='confirm'||!intent||intent.me!==me||intent.rid!==k||!$('.overlay [data-action^="hideRoom:"]'))return
     if(id===k){closeOverlay();showRoom(null)}
     await act('hideRoom',{room:k,before:intent.before})
     storage.delete(k);hideIntent=null
     if(archived&&!db.rooms.some(r=>r.archived&&!r.hidden))folder(false)
     break
   }
   case 'contactBack':profile.back();break
   case 'filterLog':hub.filter(k);break
   case 'openFolder':{
     if(!m?.folder||m.deleted||!r||modal||rec?.active())return
     if(fileDraft||editing)return announce('Сначала завершите редактирование или отправку вложения')
     let fid=m.folder.id
     const existing=db.folders?.some(f=>f.id===fid)
     if(!existing){
       const result=await act('importFolder',{id:m.id})
       if(!result||id!==r.id)return
       fid=result.folderId
     }
     if(!db.folders?.some(f=>f.id===fid))return announce('Папка недоступна')
     if(archived||editRooms||filter)folder(false)
     folders.choose(fid)
     await leaveChat()
     if(!existing&&!id)announce('Папка добавлена')
     break
   }
   case 'kind':folders.tab(k);break
   case 'editRooms':setEditRooms(!editRooms);haptic();break
   case 'pickRoom':inboxTools.toggle(k);break
   case 'roomsDeleteConfirm':if(modal==='confirm')await inboxTools.action(a);break
   case 'roomsRead':case 'roomsDelete':case 'roomsArchive':case 'roomsUndo':
     await inboxTools.action(a);break
   case 'swipePin':{
     const target=db.rooms.find(t=>t.id===k)
     if(!target||editRooms||modal)return
     rails.close();await act('pinRoom',{room:k,active:!target.pinnedAt})
     break
   }
   case 'back':await leaveChat();return
   case 'newDirect':picker('new');break
   case 'new':case 'group':case 'add':picker(a);break
   case 'close':closeOverlay();readLast();break
   case 'clearFind':setFilter('');$('.inbox .find input').focus();break
   case 'moreHits':inboxSearch.more();break
   case 'found':if(editRooms)setEditRooms(false);await openHit(node);break
   case 'room':showRoom(k);break
   case 'info':case 'chatAvatar':info(node);break
   case 'groupBack':groupProfile.back();break
   case 'groupTab':groupProfile.tab(+k);break
   case 'groupRetry':groupProfile.retry();break
   case 'groupMore':groupProfile.more();break
   case 'groupMute':
     if(group(r)&&groupProfile.active())await act('muteRoom',{active:!r.muted})
     break
   case 'threadSearch':
     if(group(r)){
       await groupProfile.release(true)
       if(!destroyed&&id===r.id&&!modal&&!groupProfile.active())threadSearch.open()
     }
     break
   case 'groupTheme':
     if(group(r)&&r.owner===me&&groupProfile.active()){
       groupProfile.dismissMenu()
       await themes.open({r,leaveProfile:()=>groupProfile.release(true),exists:key=>db.rooms.some(t=>t.id===key&&!t.hidden)})
     }
     break
   case 'reportGroup':{
     if(!group(r)||!groupProfile.active())break
     dialog('report','Пожаловаться на группу','<textarea class="field" rows="5" aria-label="Причина жалобы" maxlength="500" placeholder="Что произошло?"></textarea>'+
       btn('sendReport','Отправить жалобу','Отправить жалобу','primary','disabled'),false,true)
     const field=$('.gpEditor textarea')
     field.oninput=()=>$('.gpEditor .primary').disabled=!field.value.trim()
     break
   }
   case 'sendReport':{
     if(modal!=='report'||!group(r)||!groupProfile.editing())break
     const reason=$('.gpEditor textarea').value.trim()
     if(!reason)break
     const result=await act('reportGroup',{reason})
     if(result?.ok)announce(service.demo?'Жалоба сохранена в демо':'Жалоба отправлена')
     break
   }
   case 'dial':{
     if(rec?.active())return announce('Сначала завершите запись голосового сообщения')
     const user=k,kind=z==='video'?'video':'audio'
     if(!db.users.some(u=>u.id===user)||!hub.enabled(user,kind))return announce('Этот звонок сейчас недоступен')
     presence.idle();stopTrack();await host.onCall(user,kind);break
   }
   case 'bottom':bottom();break
   case 'self':closeOverlay();break
   case 'dm':case 'person':await act('direct',{user:k},'go');break
   case 'select':
    if(selected.has(k))selected.delete(k);else selected.add(k)
    pickRows();haptic();break
   case 'commit':await act(modal,{users:[...selected],name:gname.trim()},modal==='add'?null:'go');break
   case 'invites':await invites();break
   case 'previewInvite':await previewInvite(k,!!inviteView?.direct);break
   case 'queueBack':case 'invBack':leaveInvites();break
   case 'accept':case 'decline':{
      if(!inviteView||inviteExit||inviteView.k!==k||$('.invDecision',inviteView.el)?.hidden)return
      await act(a,{room:k},a==='accept'?'go':null)
      break
   }
   case 'rename':
     if(group(r)&&r.owner===me&&groupProfile.active()&&!modal){
       groupProfile.editGroup()
       if(groupProfile.editing())modal='rename'
     }
     break
   case 'setname':{
     if(modal==='rename'&&group(r)&&r.owner===me&&groupProfile.editing()){
       const change=groupProfile.changes()
       if(change)await act('rename',change)
     }
     break
   }
   case 'kick':confirm('Исключить из группы?','remove:'+k,'Исключить',get(k).name,true);break
   case 'revoke':confirm('Отозвать приглашение?','remove:'+k,'Отозвать',get(k).name,true);break
   case 'remove':await act('remove',{user:k});break
   case 'leave':confirm('Выйти из группы?','exit','Выйти',r.owner===me?'Права перейдут следующему участнику, активные приглашения будут отозваны.':'',true);break
   case 'exit':await act('leave');break
   case 'send':await submit();break
   case 'transcript':{
    const b=node.closest('.bub'),pos=b.getBoundingClientRect().top
    if(openTexts.has(+k))openTexts.delete(+k);else openTexts.add(+k)
    paint();const n=$('[data-mid="'+k+'"] .bub')
    const t=$('.transcript',n)
    if(t&& !reduced())t.animate([{opacity:.1,transform:'translateY(-5px)'},{opacity:1,transform:'none'}],{duration:270,easing:'ease-out'})
    if(n.getBoundingClientRect().top<$('.feed').getBoundingClientRect().top)$('.feed').scrollTop+=n.getBoundingClientRect().top-pos
    n.scrollIntoView({block:'nearest'});break
   }
   case 'round':await toggleRound(node);break
   case 'play':await play(+k);break
   case 'rate':
     if(track?.room===id&&track.id===+k){
      playback.cycle()
      motion(node,[{transform:'scale(.86)'},{transform:'scale(1.07)',offset:.55},{transform:'scale(1)'}],190)
     }
     break
   case 'plus':openAttach();break
   case 'photos':case 'docs':case 'camera':{
     if(a==='camera')$('.camera').click()
     else {const input=$('.upload');input.accept=a==='photos'?'image/*,video/*':'.pdf,.docx,.xlsx,.pptx,.zip,.txt,audio/*';input.click()}
     closeAttach();break
   }
   case 'view':case 'save':await media(+k,a==='save');break
   case 'clear':cancelReference();break
   case 'respond':respond(+k);break
   case 'jump':{
     closeOverlay()
     const gen=sceneGeneration
     if(groupProfile.active()){
       await groupProfile.release(true)
       if(gen!==sceneGeneration||destroyed||groupProfile.active())return
     }
     let first=messages(r)[0]?.id
     while(first&&+k<first&&!limit.has(id)&&!service.demo&&service.history){
       await nextPage()
       if(gen!==sceneGeneration||destroyed)return
       const next=messages(room())[0]?.id
       if(!next||next>=first)break
       first=next
     }
     jump(+k);break
   }
   case 'react':await act('react',{id:+k,emoji:z});pulseReaction(+k,z);break
   case 'options':options(+k);break
   case 'copy':
     if(modal!=='options'||menuId!==+k||!m||m.deleted)return
     await copyText(node,m.text||m.file?.transcript,announce,()=>{
       if(modal==='options'&&menuId===+k&&!paletteOpen)route('close').catch(fail)
     })
     break
   case 'edit':
     if(fileDraft)return announce('Сначала завершите отправку вложения')
     remember();editing=+k;reply=null;$('.entry').value=m.text;fit();renderRef();$('.entry').focus();break
   case 'delete':confirm('Удалить сообщение?','removeMsg:'+k,'Удалить','Сообщение исчезнет у всех участников.');break
   case 'removeMsg':await erase([+k]);break
   case 'older':await nextPage();break
   }
   host.onChange?.({page:callProfile.active()?'callProfile':profile.active()?'profile':modal||(groupProfile.active()?'info':id?'dialog':hub.page()==='chats'?'inbox':hub.page()),role:get(me).role})
 }
 function callsChanged(){
    if(destroyed||!db)return
    hub.render()
    callProfile.update()
    profile.renderActions()
    const active=!!host.isCallActive?.()
    if(active){profile.pause();stopTrack()}
    if(!room())return
    if(active&&rec?.active())rec.cancel()
    const mic=$('.compose .mic');if(mic)mic.disabled=active
 }
 function clicked(e){
    if(e.target.closest('.callMount,.callProfile,.profileScreen,.themeStage'))return

    if(rails.intercept(e))return
    const line=e.target.closest('.feed .line')
    if(marked.size&&line&&!busy&&!sending){e.preventDefault();togglePick(+line.dataset.mid);return}
    const link=e.target.closest('a.messageLink')
   if(link){e.preventDefault();openOut(link.href);return}
   if(e.target.closest('.roundSeek,.roundDial'))return
    const node=e.target.closest('[data-action]')
    if(!node){
      if(e.target===$('.overlay')||e.target.matches('.context')){closeOverlay();readLast()}
      else if(e.target.closest('.feed')&&!e.target.closest('input')){
        closeAttach()
        const bubble=e.target.closest('.bub');if(bubble)gestures.clicked(e,()=>options(+bubble.closest('[data-mid]').dataset.mid))
      }
      return
    }
    if(!root.contains(node)||node.dataset.action==='mic')return
    const [a,k,z]=node.dataset.action.split(':')
    const perform=()=>route(a,k,z,node).catch(fail)
    if(a==='view')gestures.clicked(e,perform);else perform()
 }
 const events=new AbortController()
 const bind=(el,ev,fn)=>el.addEventListener(ev,fn,{signal:events.signal})
 function back(){
   if(folders.back()||themes.dismiss()||rails.close()||callProfile.back()||profile.back())return true
   if(modal==='invites'){leaveInvites();return true}
   if(modal){closeOverlay();return true}
   if(groupProfile.back()||threadSearch.close())return true
   if(marked.size){clearPick();return true}
   if($('.attach')&&!$('.attach').hidden){closeAttach();return true}
   if(rec?.active()){rec.cancel();return true}
   if(reply||editing||fileDraft){cancelReference();return true}
   if(leaving)return true
   if(editRooms){setEditRooms(false);return true}
   if(id){leaveChat().catch(fail);return true}
   if(filter&&hub.page()==='chats'){setFilter('');return true}
   if(archived){folder(false);return true}
   
   return false
 }
 function teardown(){
   if(destroyed)return
   endPreview()
   destroyed=true;leaving?.cancel();host.destroy?.();sequence++;unsub?.();service.dispose?.();clearInterval(reloadTimer);clearTimeout(notimer);release()
   resetPages();storage.clear();history.clear();events.abort();root.replaceChildren()
 }
 const copyText=wireClipboard({root,signal:events.signal,allowExternal:externalSharing,announce})
 const dissolve=wireDissolve({root,signal:events.signal,reduced})
 const presence=wirePresence({service,signal:events.signal,uid})
 const themes=wireChatThemes({root,service,signal:events.signal,icon,esc,ava,role,lastSeen,actor:()=>me,room,act,haptic,reduced,motion,stopTrack,allowLocal:externalSharing,showRoom,onDone(){readLast();host.onChange?.({page:id?"dialog":hub.page(),role:get(me).role})}})
 const threadSearch=wireThreadSearch({root,signal:events.signal,service,icon,esc,btn,ava,get,now,day,summary,room,messages,
   me:()=>me,motion,reduced,fail,haptic,jump:mid=>route('jump',String(mid))})
 const rails=wireRowActions({root,signal:events.signal,btn,esc,icon,haptic,reduced})
 const gestures=wireChatGestures({root,signal:events.signal,icon,reduced,options,rails,pager:()=>folders?.pager,
   allowReply:mid=>!threadSearch.active()&&!marked.size&&!busy&&!modal&&!editing&&!sending&&!rec?.active()&&msg(mid)&&!msg(mid).deleted,
   allowBack:()=>!threadSearch.active()&&!leaving&&!marked.size&&!!id&&!busy&&!modal&&!editing&&!sending&&!rec?.active()&&!fileDraft,
   stopEntry,showList:finishBack,closePanel:()=>route('close').catch(fail),
   reply:respond,heart:mid=>heart(mid).catch(fail)
 })
 shell()
 // In split view the invitation occupies only the detail pane. Release its
 // read-only session before a sidebar action (also keyboard activation).
 const returnToList=e=>{
   if(modal!=='invites'||busy||!e.target.closest('.inbox,.hubDock'))return
   if(e.target.closest('button,input,.find'))closeOverlay()
 }
 for(const type of ['pointerdown','focusin','click'])root.addEventListener(type,returnToList,{capture:true,signal:events.signal})
 // Reflow the existing thread on resize. Keep the end pinned only when reading there.
 let atEnd=true,lastW=0,lastH=0
 const observer=new ResizeObserver(([entry])=>{
   const {width,height}=entry.contentRect
   if(lastW===width&&lastH===height)return
   lastW=width;lastH=height
   gestures.reset()
   hub?.resize();groupProfile?.dismissMenu()
   if(modal==='invites')fitInvites()
   if(!id||destroyed)return
   const follow=atEnd
   fit()
   if(follow)bottom()
   if(modal==='options')closeOverlay()
 })
 observer.observe(root)
 events.signal.addEventListener('abort',()=>observer.disconnect(),{once:true})
 bind(root,'pointerdown',()=>root.classList.add('pointerInput'))
 bind(root,'keydown',()=>root.classList.remove('pointerInput'))
 bind(root,'click',clicked)
 bind(root,'callschange',callsChanged)
 bind(root,'input',e=>{if(e.target.dataset.seek)play(+e.target.dataset.seek,+e.target.value/1000).catch(fail)})
 bind(root,'keydown',e=>{if(e.key==='Escape')back()})
 bind(document,'visibilitychange',()=>{if(!document.hidden){poll();readLast()}else {if(rec?.active())rec.cancel();profile.pause();stopTrack()}})
 bind(root,'paste',e=>{const f=e.clipboardData?.files?.[0];if(f&&room()&&!modal&&!threadSearch.active()&&!folders.active()&&!themes.active()&&!profile.active()&&!groupProfile.active()&&!editing&&!sending){e.preventDefault();choose(f)}})
 bind(root,'dragover',e=>e.preventDefault())
 bind(root,'drop',e=>{e.preventDefault();const f=e.dataTransfer?.files?.[0];if(f&&room()&&!modal&&!threadSearch.active()&&!folders.active()&&!themes.active()&&!profile.active()&&!groupProfile.active()&&!editing&&!sending)choose(f)})
 if(!service.demo&&!service.subscribe)reloadTimer=setInterval(poll,1800)
 const relativeTime=setInterval(()=>{if(!document.hidden&&!destroyed&&db){syncLive();hub.render();callProfile.update();profile.renderActions()}},30000)
 events.signal.addEventListener('abort',()=>clearInterval(relativeTime),{once:true})
 let unsub
 try{unsub=service.subscribe?.(()=>{pendingSync=true;syncPending()})}
 catch(error){teardown();throw error}
 const ready=refresh(true).then(()=>{if(!destroyed&&db)presence.start()}).catch(fail)
   .finally(()=>{starting=false;syncPending()})
 return {ready,destroy:teardown,back,refreshCalls:callsChanged,openTab:tab=>route('tab',tab),openUser:user=>{callProfile.release();profile.release();return act('direct',{user},'go')},openChat:rid=>{callProfile.release();profile.release();showRoom(rid)},openProfile:user=>openPerson(user),openCallProfile,refresh:()=>refresh(true),seen:readLast,
   pause(){if(destroyed)return;if(rec?.active())rec.cancel();presence.idle();profile.pause();stopTrack()
     for(const v of $$('.roundNote video'))v.pause()},
   resume(){if(!destroyed)for(const key of $$('.roundNote[data-visible]'))previewRound(key,true)},
   async switchUser(u){if(destroyed||!service.demo||busy||sending)return;service.switchUser(u);await refresh(true);host.onChange?.({page:id?'dialog':hub.page()==='chats'?'inbox':hub.page(),role:get(me).role})}}
}

const paintIcon=(name,size=21)=>'<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(icons[name]||'')+'</svg>'
const plain=x=>String(x??'').replace(/[<>"'&]/g,k=>({'<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','&':'&amp;'}[k]))
// Стрелка «назад» на наших экранах (загрузка, сбой, закрытый доступ) — та же, что рисует пакет.
const CLOSE_KEY='<button class="cursor-interaction ic glass exitTeam hubClose" type="button" aria-label="Вернуться в AMBAR" data-action="hubClose">'+paintIcon('ChevronLeft',23)+'</button>'
const REOPEN='Закройте приложение и откройте заново'
const grayRows=size=>('<div class="tmRow"><i style="--av:'+size+'px"></i><span><b></b><b></b></span></div>').repeat(9)

// ── связь с сервером ─────────────────────────────────────────────────────────
// Сообщения комнаты приходят, только когда в ней что-то изменилось: страница говорит, какой
// вид каждой комнаты у неё уже есть (have), и достаёт прежние сообщения из своей памяти.
function makeWire({api,headers,awake,dress}){
 const rooms=new Map(),flying=new Set(),files=new Map(),pics=new Map()
 let tag='',last=null,turn=0,dead=false,wakeUp=null,filesSize=0
 async function call(path,{body,raw,head,blob,keepalive=false,wait=16000}={}){
  if(dead)throw new DOMException('closed','AbortError')
  const stop=new AbortController(),timer=setTimeout(()=>stop.abort(),wait)
  flying.add(stop)
  try{
   const res=await fetch(api()+path,{method:body||raw?'POST':'GET',cache:'no-store',keepalive,signal:stop.signal,
    headers:{...headers(),...(body?{'Content-Type':'application/json'}:{}),...head},body:raw||(body?JSON.stringify(body):undefined)})
   if(!res.ok){
    let a=null
    try{a=await res.json()}catch{}
    const word=String(a?.error||''),code=String(a?.code||'')||(/^[a-z_]+$/.test(word)?word:'')
    const say=/[а-яё]/i.test(word)?word:res.status===401?REOPEN:res.status===403?'Доступ закрыт':'Сервер не ответил. Повторите попытку'
    throw Object.assign(Error(say),{status:res.status,code,payload:a})
   }
   return blob?await res.blob():await res.json()
  }finally{clearTimeout(timer);flying.delete(stop)}
 }
 const pause=ms=>new Promise(done=>setTimeout(done,ms))
 // Первый снимок сорвался — повторяем сами: на экране всё это время серые строки.
 async function ask(body){
  for(const ms of last?[]:[1600,3200]){
   try{return await call('/api/team/state',{body})}
   catch(e){if(dead||e.status&&e.status<500)throw e}
   await pause(ms)
  }
  return call('/api/team/state',{body})
 }
 async function state(force){
  if(last&&!awake())return null
  const my=++turn,have={}
  for(const [id,c] of rooms)have[id]=c.v
  let a=await ask({have,open:true,pics:[...pics.keys()],...(!force&&tag?{tag}:{})})
  if(a.same)return null
  if(a.rooms.some(r=>!r.messages&&!rooms.has(r.id)))a=await ask({have:{},open:true,pics:[...pics.keys()]})
  // Фото контакта и группы приезжает один раз; потом сервер называет его меткой «#…».
  for(const [mark,data] of Object.entries(a.pictures||{}))pics.set(mark,data)
  const used=new Set()
  const photo=v=>{
   if(typeof v!=='string'||v[0]!=='#')return v||''
   used.add(v.slice(1))
   return pics.get(v.slice(1))||''
  }
  const list=a.rooms.map(r=>{
   const pic='picture' in r?{picture:photo(r.picture)}:{}
   if(r.messages){rooms.set(r.id,{v:r.v,messages:r.messages,pins:r.pins||[]});return {...r,...pic,messages:r.messages.slice(),pins:(r.pins||[]).slice()}}
   const c=rooms.get(r.id)
   return {...r,...pic,messages:c.messages.slice(),pins:c.pins.slice()}
  })
  const people=a.users.map(u=>u.contact?{...u,contact:{...u.contact,picture:photo(u.contact.picture)}}:u)
  const now={...a,rooms:list,users:dress(people)}
  delete now.tag;delete now.pictures
  if(my===turn){
   tag=a.tag||'';last=now
   const live=new Set(list.map(r=>r.id))
   for(const id of rooms.keys())if(!live.has(id))rooms.delete(id)
   for(const mark of pics.keys())if(!used.has(mark))pics.delete(mark)
  }
  return now
 }
 // Прослушанное и просмотренное второй раз с сервера не тянем, пока раздел жив.
 function fileOf(f){
  if(!f?.id)return Promise.reject(Error('Файл недоступен'))
  const old=files.get(f.id)
  if(old){files.delete(f.id);files.set(f.id,old);return old}
  const get=call('/api/team/file/'+encodeURIComponent(f.id),{blob:true,wait:90000})
  files.set(f.id,get)
  get.then(b=>{
   get.size=b.size;filesSize+=b.size
   for(const [id,p] of files){
    if(filesSize<=48*1024*1024)break
    if(p===get||p.size===undefined)continue
    files.delete(id);filesSize-=p.size
   }
  },()=>{if(files.get(f.id)===get)files.delete(f.id)})
  return get
 }
 function goodName(name){
  const s=String(name||'Файл').replace(/[/\\\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/g,'_')
  if(s.length<=120)return s
  const dot=s.lastIndexOf('.'),tail=dot>0&&s.length-dot<12?s.slice(dot):''
  return s.slice(0,120-tail.length)+tail
 }
 const service={
  subscribe(fn){wakeUp=fn;return ()=>{wakeUp=null}},
  dispose(){dead=true;wakeUp=null;for(const c of flying)c.abort();rooms.clear();files.clear();pics.clear();last=null},
  state,
  history:async(room,before)=>(await call('/api/team/history',{body:{room,before}})).messages,
  searchMessages:(query,before=null,archivedOnly=false)=>call('/api/team/search',{body:{query,before,archivedOnly}}),
  act({attachment,...body}){
   const gone=body.op==='presence'&&!body.online
   if(body.op==='presence'&&!gone&&!awake())return Promise.resolve({})
   return call('/api/team/action',{body,keepalive:gone})
  },
  blob:fileOf,
  // round — видеосообщение («кружок»): сервер сам читает из файла кадр и длительность.
  upload:(room,file,voice,duration,round=false)=>call('/api/team/upload',{raw:file,wait:150000,
   head:{'Content-Type':'application/octet-stream','X-Team-File':encodeURIComponent(JSON.stringify(
    {room,name:goodName(file.name),mime:file.type||'',duration:Number(duration)||0,voice:!!voice,...(round?{round:true}:{})}))}})
 }
 return {service,last:()=>last,poke:()=>wakeUp?.()}
}

// ── раздел на странице ───────────────────────────────────────────────────────
let made=null
function mount(opts){return made||(made=instance(opts||{}))}
function instance(opts){
 const hooks=opts.hooks||{}
 const engine=()=>{try{return opts.engine?.()||null}catch{return null}}
 const phone=()=>{try{return opts.calls?.()||null}catch{return null}}
 const tell=(name,...a)=>{try{return hooks[name]?.(...a)}catch(e){console.warn('[team]',name,e)}}
 const hostEl=document.createElement('div')
 hostEl.id='ambarTeam';hostEl.dataset.open='0';hostEl.inert=true
 const shadow=SHADOW=hostEl.attachShadow({mode:'open'})
 shadow.innerHTML='<style>'+CSS+'</style><div class="tmBox"></div>'
 const box=shadow.querySelector('.tmBox')
 ;(opts.parent||document.body).append(hostEl)
 const life=new AbortController(),on=(el,ev,fn,o)=>el?.addEventListener(ev,fn,{...o,signal:life.signal})
 let shown=false,ui=null,wire=null,page='calls',unread=0,pick=!!opts.pick,want={},syncWait=0

 // ── люди: карточка в чатах ↔ ключ звонка ──
 // У планшета операторов и у тех, кто остался только в журнале, карточки нет: им — местный номер.
 const locals=new Map()
 const local=key=>{let n=locals.get(key);if(!n){n='x'+(locals.size+1);locals.set(key,n)}return n}
 const idFor=r=>r.sid||local(String(r.key))
 const board=key=>String(key).startsWith('dev:')
 const roster=()=>engine()?.roster||[]
 const keyFor=id=>{const r=roster().find(r=>idFor(r)===id);return r?String(r.key):''}
 const idOf=key=>{const r=roster().find(r=>String(r.key)===key);return r?idFor(r):null}
 const log=()=>phone()?.log?.()||[]
 // device — планшет операторов: ему звонят, но не пишут. aside — человек вне списка контактов.
 function dress(users){
  const known=new Set(users.map(u=>u.id)),more=[]
  const add=(id,u)=>{if(!known.has(id)){known.add(id);more.push({id,inviteOnly:false,username:'',staffCode:'',online:false,lastSeen:0,extra:true,...u})}}
  for(const r of roster())if(board(r.key))add(idFor(r),{name:String(r.name||''),role:'op',label:'Общий планшет',device:true,online:r.online===true})
  for(const r of log()){
   const kind=r.key.split(':')[0]
   add(idFor(r),{name:r.name,role:kind==='star'?'star':kind==='drv'?'driver':'op',aside:true,...(board(r.key)?{label:'Общий планшет',device:true}:{})})
  }
  return [...users,...more]
 }
 function redress(){
  const users=wire?.last()?.users
  if(users)users.splice(0,users.length,...dress(users.filter(u=>!u.extra)))
 }

 // ── что раздел спрашивает у приложения ──
 const talking=()=>!!engine()?.call
 const covered=()=>!shown||phone()?.mode?.()==='call'
 const mark=(kind,id,yes)=>{
  const key=keyFor(id)
  if(!key||!phone()?.mark?.(kind,key,yes))throw Error('Нет связи')
 }
 const host={
  startTab:'calls',
  getCalls:()=>log().map(r=>({user:idFor(r),ts:r.ts,kind:r.video?'video':'audio',direction:r.dir,duration:r.talk,unread:r.fresh,
   result:r.result==='timeout'&&r.dir==='in'?'missed':['answered','cancelled','declined'].includes(r.result)?r.result:'other'})),
  getMissedCount:()=>phone()?.unread?.()||0,
  getFavorites:()=>(phone()?.favs?.()||[]).map(idOf).filter(Boolean),
  setFavorite:(id,yes)=>mark('fav',id,yes),
  getQuickCall:()=>{const k=phone()?.quick?.();return k?idOf(k):null},
  setQuickCall(id){const now=host.getQuickCall();if(id||now)mark('quick',id||now,!!id)},
  callsReady:()=>{const c=engine();return !c||!!(c.me||c.roster?.length)},
  micNotice:()=>phone()?.perm?.()||'',
  isCallActive:talking,
  resumeCall:()=>phone()?.resume?.(),
  canCall:(id,kind)=>!talking()&&tell('mayCall')!==false&&!!phone()?.can?.(keyFor(id),kind==='video'),
  canVideo:()=>true,
  onCall(id,kind){const key=keyFor(id);if(key)phone()?.dial(key,kind==='video')},
  haptic:()=>tell('haptic','selection'),
  leaveSection:()=>close(),
  isCovered:covered,
  onDenied:denied,
  onChange(x){page=x.page;journal()}
 }
 // Журнал на экране — пропущенные прочитаны: цифра на трубке гаснет.
 function journal(){
  if(ui&&wire.last()&&!covered()&&!document.hidden&&page==='calls'&&phone()?.unread?.()){phone().see();ui.refreshCalls()}
 }
 const sync=()=>{if(shown&&ui&&!document.hidden)wire.poke()}
 const syncSoon=()=>{clearTimeout(syncWait);syncWait=setTimeout(sync,450)}

 // ── экраны, которых в пакете нет: загрузка, сбой, закрытый доступ ──
 const topHtml=title=>'<div class="hubHead">'+CLOSE_KEY+'<h1>'+title+'</h1><span></span></div>'
 const heading=()=>topHtml(host.startTab==='contacts'?'Контакты':'Звонки')
 function skeleton(root){
  if(host.startTab==='chats')root.querySelector('.rows').innerHTML=grayRows(56)
  else root.querySelector('.hubPane').innerHTML=heading()+'<div class="find hubFind"></div><div class="scroll hubScroll">'+grayRows(46)+'</div>'
 }
 function trouble(root){
  const pic=typeof window.loadFail==='function'?window.loadFail():'<div class="blank">Не удалось загрузить</div>'
  const body='<div class="tmFail">'+pic+'<button class="cursor-interaction tmRetry" type="button" data-action="tmRetry">Попробовать ещё раз</button></div>'
  if(host.startTab==='chats')root.querySelector('.rows').innerHTML=body
  else root.querySelector('.hubPane').innerHTML=heading()+body
 }
 function cover(text,glyph){
  box.innerHTML='<div id="amt" aria-label="Связь"><div class="layout"><section class="hubPane">'+topHtml('Связь')+
   '<div class="blank tmCover">'+paintIcon(glyph,34)+'<span>'+plain(text)+'</span></div></section></div></div>'
 }
 function drop(){
  const old=ui
  ui=null
  old?.destroy()
  wire?.service.dispose()
  wire=null
 }
 // Сервер не признал человека. Водителя, у которого отвязали телефон, уводит сама страница.
 function denied(error){
  ui=null
  wire?.service.dispose();wire=null
  if(tell('denied',error.code||'',error)===true){close();return}
  if(error.code==='no_person')cover('Сначала выберите оператора','Headset')
  else cover(error.status===401?REOPEN:error.message,'LockKeyhole')
 }
 function build(){
  host.startTab=want.tab||(want.chat||want.user?'chats':'calls')
  page=host.startTab==='chats'?'inbox':host.startTab
  box.innerHTML='<div id="amt" aria-label="Связь"></div>'
  const root=box.firstChild
  const mine=wire=makeWire({api:()=>String(opts.api?.()||''),headers:()=>opts.headers?.()||{},awake:()=>shown,dress})
  ui=mountTeam(root,wire.service,host)
  skeleton(root)
  ui.ready.then(()=>loaded(root,mine))
 }
 function loaded(root,mine){
  if(wire!==mine)return
  if(!wire.last()){trouble(root);return}
  go();journal()
 }
 function retry(){
  const root=box.firstChild,mine=wire
  if(!ui||wire.last())return
  skeleton(root)
  ui.refresh().catch(()=>{}).then(()=>loaded(root,mine))
 }
 // Вкладку нажали раньше, чем приехали данные: раздел собирается сразу на ней.
 function early(e){
  const tab=e.target.closest?.('.hubTab')?.dataset.tab
  if(!tab||!ui||wire.last()||tab===host.startTab)return
  e.stopPropagation()
  drop();want={tab};build()
 }
 box.addEventListener('click',early,{capture:true,signal:life.signal})
 function go(){
  const to=want
  want={}
  if(!ui||!wire.last())return
  if(to.chat)ui.openChat(to.chat)
  else if(to.user)ui.openUser(to.user).catch(()=>{})
  else if(to.tab&&page!==(to.tab==='chats'?'inbox':to.tab))ui.openTab(to.tab).catch(()=>{})
 }

 // ── открыть, закрыть, назад ──
 const backKey=()=>window.Telegram?.WebApp?.BackButton
 function backShown(yes){
  const b=backKey()
  if(!b)return
  try{if(yes){b.onClick(stepBack);b.show()}else{b.offClick(stepBack);b.hide()}}catch{}
 }
 // «Назад» телеграма: сначала экран вызова, потом шаг внутри раздела, в корне — закрыть.
 function stepBack(){
  if(phone()?.mode?.()==='call'){phone().back();return true}
  if(!(ui&&ui.back()))close()
  return true
 }
 function open(where={}){
  want=where
  if(!shown){
   shown=true
   hostEl.dataset.open='1';hostEl.inert=false
   document.documentElement.classList.add('team-open')
   tell('cover',true);backShown(true)
   if(!matchMedia('(prefers-reduced-motion: reduce)').matches)
    box.animate([{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],{duration:220,easing:'cubic-bezier(.16,.85,.25,1)'})
  }
  keyboard()
  if(pick)cover('Сначала выберите оператора','Headset')
  else if(!ui)build()
  else{redress();ui.refreshCalls();go();sync();ui.seen();ui.resume()}
  journal()
 }
 function close(){
  if(!shown)return
  shown=false
  ui?.pause()
  shadow.activeElement?.blur()
  hostEl.dataset.open='0';hostEl.inert=true
  document.documentElement.classList.remove('team-open')
  backShown(false);tell('cover',false)
 }
 // Другой оператор на планшете, скрытый режим: прежний человек уходит со всем, что было на экране.
 function reset(){
  drop();box.replaceChildren();locals.clear()
  unread=0;tell('badge',0)
  if(shown)open()
 }
 function destroy(){
  close();drop();life.abort();clearTimeout(syncWait);clearInterval(beat)
  hostEl.remove();SHADOW=null;made=null   // число на кнопке остаётся: раздел закрыл скрытый режим, а не чтение
 }

 // ── события движка звонков: страница пересылает их все ──
 function event(t,d){
  if(t==='team'){
   unread=Math.max(0,Number(d?.unread)||0)
   tell('badge',unread)
   if(shown)sync()
   else if(d?.ring&&!document.hidden)tell('haptic','light')
   return
  }
  if(!ui)return
  if(t==='ready'||t==='roster'||t==='recent')redress()
  ui.refreshCalls()
  if(t==='ready'||t==='roster')syncSoon()
  if(t==='ready'||t==='recent')journal()
  if(t==='ended'||t==='failed')setTimeout(()=>{ui?.seen();ui?.resume();journal()},600)
 }

 // ── клавиатура ──
 // Слой всегда во всё окно: сжимается только экран внутри него и только пока человек печатает.
 // Клавиатура открыта — нижнего отступа нет. Высоту сравниваем с самой большой при этой ширине:
 // в телеграме короче становится само окно, а не только видимая часть (как в поддержке).
 const typing=a=>!!a&&(a.tagName==='TEXTAREA'||a.isContentEditable===true||
  a.tagName==='INPUT'&&!/^(?:button|checkbox|color|date|file|hidden|image|radio|range|reset|submit)$/i.test(a.type||''))
 let wide=0,tall=0
 function keyboard(e){
  if(!shown)return
  const v=window.visualViewport,app=window.Telegram?.WebApp
  const busy=typing(e?.type==='focusout'?e.relatedTarget:shadow.activeElement)
  box.classList.toggle('typing',busy)
  box.classList.toggle('sheet',app?.isExpanded===false)
  if(v&&Math.abs(v.scale-1)>.01)return
  const seen=v?.height||window.innerHeight
  box.style.setProperty('--vh',Math.round(Math.min(seen,app?.viewportHeight||seen))+'px')
  box.style.setProperty('--vo',Math.round(v?.offsetTop||0)+'px')
  const high=busy?seen:Math.max(window.innerHeight,seen)
  if(wide!==window.innerWidth){wide=window.innerWidth;tall=0}
  tall=Math.max(tall,window.innerHeight,high)
  box.classList.toggle('kb',tall-high>120)
 }
 on(window.visualViewport,'resize',keyboard);on(window.visualViewport,'scroll',keyboard)
 on(window,'resize',keyboard)
 on(shadow,'focusin',keyboard);on(shadow,'focusout',keyboard)
 try{window.Telegram?.WebApp?.onEvent?.('viewportChanged',()=>keyboard())}catch{}

 // Эти кнопки работают и там, где пакета ещё нет или уже нет: загрузка, сбой, закрытый доступ.
 on(shadow,'click',e=>{
  const b=e.target.closest?.('[data-action=hubClose],[data-action=tmRetry],[data-action=micAccess]')
  if(!b)return
  e.stopPropagation()
  tell('haptic','selection')
  if(b.dataset.action==='hubClose')close()
  else if(b.dataset.action==='tmRetry')retry()
  else phone()?.askMic?.()
 },{capture:true})
 on(document,'visibilitychange',()=>{if(!document.hidden)journal()})
 const beat=setInterval(sync,25000)

 return {
  el:hostEl,open,close,event,reset,destroy,
  back:stepBack,isOpen:()=>shown,unread:()=>unread,
  state(s){
   if(s&&'pick' in s&&!!s.pick!==pick){pick=!!s.pick;reset()}
  }
 }
}

window.AmbarTeamUI={mount:mount,build:'bd665985dc4f'};
})();
