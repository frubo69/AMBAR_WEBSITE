/* AMBAR · звонки: общий вид телефона для STAR, оператора и водителя.
   Собрано tools/build_calls_ui.py из calls_ui/pkg (пакет AMBAR-Calls-UI с дополнением 02,
   как присланы)
   и calls_ui/adapter.js (связка с vendor/ambar-call.js). Руками не править.
   Значки: Lucide (ISC), шрифт: Manrope (OFL) — лицензии в calls_ui/pkg/. */
(function(){
var CSS="#ap27{--base:#0c0b11;--surface:#191820;--line:#ffffff13;--muted:#aaa7b5;--light:#f8f6f1;--gold:#f3d090;--jade:#65dbac;--red:#ff7f80;--people:none;--supply:none;font:500 15px/1.3 AmbarMan,-apple-system,BlinkMacSystemFont,Arial,sans-serif;letter-spacing:-.28px;margin:auto;color:var(--light);width:100%;isolation:isolate;position:relative;display:flex;flex-direction:column;align-items:center;-webkit-tap-highlight-color:transparent;color-scheme:dark;font-variant-numeric:tabular-nums}\n#ap27 *{box-sizing:border-box;min-width:0}\n#ap27 [hidden]{display:none!important}\n#ap27 button,#ap27 input,#ap27 select{font:inherit;color:inherit;letter-spacing:inherit;background:none;border:0;padding:0;outline-offset:-3px;margin:0}\n#ap27 button,#ap27 select{-webkit-appearance:none;appearance:none;touch-action:manipulation;cursor:pointer;user-select:none;transition:scale .18s,background-color .2s}\n#ap27 button{display:flex;flex-shrink:0;align-items:center;justify-content:center;gap:7px;line-height:1.24}\n#ap27 button:active{scale:.95}\n#ap27 button:focus-visible,#ap27 select:focus-visible,#ap27 input:focus-visible{outline:2px solid #f3d090}\n#ap27 input{font-size:16px}\n#ap27 input[type=search]::-webkit-search-cancel-button{display:none}\n#ap27 svg{display:block;flex:none}\n#ap27 h1,#ap27 h2,#ap27 h3,#ap27 p,#ap27 strong,#ap27 small,#ap27 time,#ap27 b,#ap27 i{font:inherit;margin:0;letter-spacing:inherit}\n#ap27 strong,#ap27 b{font-weight:710}\n#ap27 h1,#ap27 h2{font-weight:760;letter-spacing:-1.3px}\n#ap27 h1{font-size:30px}\n#ap27 h2{font-size:28px}\n#ap27 h3{font-size:12px;line-height:18px;font-weight:690;color:#b1abba;letter-spacing:.25px}\n#ap27 p,#ap27 small{color:var(--muted)}\n#ap27 small{font-size:13px}\n#ap27 .ic,#ap27 .plain,#ap27 .glass{width:44px;height:44px;border-radius:50%}\n#ap27 .glass,#ap27 .plain{background:#27262f;box-shadow:inset 0 0 0 1px #ffffff0f;color:#f6f3f5}\n#ap27 .plain{background:#1b1a23}\n#ap27 .glass{background:linear-gradient(145deg,#45424a,#292730);box-shadow:inset 0 1px 0 #ffffff35,inset 0 -1px 0 #ffffff0a,0 2px 6px #0001}\n#ap27 .gold,#ap27 .chosen,#ap27 .filled{color:var(--gold)}\n#ap27 .filled svg{fill:currentColor}\n#ap27 .lab{width:min(440px,100%);display:flex;flex-direction:column;gap:4px;padding:5px 7px;margin:0 auto 5px;color:#cfccd7;font-size:12.5px;line-height:1.4;letter-spacing:-.15px;font-weight:650;flex:none}\n#ap27 .labs{display:flex;align-items:center;gap:3px;background:#1a1921;border-radius:15px;box-shadow:inset 0 0 0 1px #ffffff10;padding:3px}\n#ap27 .roles{display:flex;flex:1}\n#ap27 .labs button{height:36px;border-radius:12px;padding:0 6px;min-width:35px}\n#ap27 .roles button{flex:1}\n#ap27 .labs .sel,#ap27 .labs .sound[aria-label=\"Выключить звуки\"]{background:#3a312b;color:var(--gold);box-shadow:inset 0 1px 0 #ffffff0e}\n#ap27 .labs .os{border-left:1px solid #ffffff1a;border-radius:0;color:#e3ddda;min-width:42px}\n#ap27 .scenarios{background:#15141c}\n#ap27 .picker{position:relative;flex:1;height:35px;color:#f0eced}\n#ap27 .picker select{appearance:none;position:absolute;inset:0;text-align:center;text-align-last:center;width:100%;padding:0 20px}\n#ap27 .picker:after{position:absolute;right:9px;top:11px;width:7px;height:7px;content:\"\";border-bottom:1.6px solid currentColor;border-right:1.6px solid currentColor;transform:rotate(45deg);pointer-events:none}\n#ap27 .scenarios button{width:40px}\n#ap27 .holder{position:relative;overflow:hidden;flex:none;border-radius:36px;max-width:100%;background:var(--base);box-shadow:0 0 0 1px #83819344}\n#ap27 .glassbox{transform-origin:top left}\n#ap27 .device{height:100%;width:100%;display:flex;flex-direction:column;position:relative;overflow:hidden;background:radial-gradient(95% 58% at 63% -20%,#2d2327,transparent),var(--base);--u:20px;--nav:88px;--pad:16px}\n#ap27 .device.narrow{--u:14px;--pad:11px}\n#ap27 .device.android{--u:16px}\n#ap27 .system{height:48px;display:flex;align-items:center;justify-content:space-between;padding:0 27px 0 34px;flex-shrink:0;font-size:15px;font-weight:700;position:relative;z-index:2}\n#ap27 .system>div,#ap27 .backline,#ap27 .title,#ap27 .callnav,#ap27 .favhead,#ap27 .logohead,#ap27 .brightness,#ap27 .choosebar,#ap27 .contactactions{display:flex;align-items:center;gap:6px}\n#ap27 .system .signal{height:12px;color:inherit}\n#ap27 .android .system{padding:0 18px;font-size:13px;height:35px}\n#ap27 .tg .system{height:100px;padding:48px 12px 0;align-items:center;background:#100f16}\n#ap27 .tg .system span{font-size:14px;background:#25242b;border-radius:20px;padding:8px 13px}\n#ap27 .hosted .system,#ap27 .hosted .indicator{display:none}\n#ap27 .hosted{--pad:11px;--nav:78px}\n#ap27 .indicator{width:31%;height:4px;position:absolute;bottom:7px;border-radius:6px;pointer-events:none;background:#eeedf4;align-self:center;z-index:20}\n#ap27 .stage{position:relative;flex:1;overflow:hidden;container-type:size;--lift:0px}\n#ap27 .background,#ap27 .session,#ap27 .compact,#ap27 .layers,#ap27 .full,#ap27 .detail,#ap27 .launch,#ap27 .film,#ap27 .shade,#ap27 .stream,#ap27 .lamp,#ap27 .scrim{position:absolute;inset:0}\n#ap27 .background{top:var(--lift);display:flex;overflow:hidden}\n#ap27 .hasmini{--lift:60px}\n#ap27 .rail,#ap27 .personpage,#ap27 .launch{padding:0 var(--u);display:flex;flex-direction:column;height:100%;width:100%;position:relative}\n#ap27 .title,#ap27 .backline,#ap27 .callnav,#ap27 .logohead{padding:8px 0 11px;flex-shrink:0;justify-content:space-between}\n#ap27 .title h1{flex:1;margin:0 0 0 5px}\n#ap27 .title .plain,#ap27 .backline .plain{background:none;box-shadow:none}\n#ap27 .title .plain:first-child,#ap27 .backline .plain:first-child{margin-left:-11px}\n#ap27 .title button:last-child{margin-right:-5px}\n#ap27 .title{gap:2px}\n#ap27 .backline,#ap27 .callnav{height:66px;display:grid;grid-template-columns:44px 1fr 44px}\n#ap27 .brand{font-family:Georgia,serif;font-size:14px;letter-spacing:4.2px;text-indent:4.2px;line-height:24px;color:var(--gold);border-block:1px solid #bf966333;justify-self:center}\n#ap27 .backline .brand{grid-column:2}\n#ap27 .search,#ap27 .perm{display:none;height:48px;border-radius:16px;flex-shrink:0;background:#1d1b25;color:#bab6c3;align-items:center;padding:0 6px 0 14px;gap:10px;margin-bottom:9px}\n#ap27 .searchon,#ap27 .perm{display:flex}\n#ap27 .search input{flex:1;font-size:16px;color:#fff;height:100%}\n#ap27 .perm{background:#312921;color:var(--gold);font-size:14px;font-weight:670;text-align:left}\n#ap27 .perm span{flex:1}\n#ap27 .pins{padding:0 0 18px}\n#ap27 .favhead{height:34px;justify-content:space-between;margin-bottom:7px}\n#ap27 .favhead h3{font-size:15px;letter-spacing:-.3px;color:#e2dee6}\n#ap27 .editfav{width:44px;height:44px;color:var(--gold);margin-right:-10px}\n#ap27 .favrow,#ap27 .feed,#ap27 .detail,#ap27 .scrollchoices,#ap27 .sheet{overflow:auto;overscroll-behavior:contain;scrollbar-width:none;-webkit-overflow-scrolling:touch}\n#ap27 .favrow::-webkit-scrollbar,#ap27 .feed::-webkit-scrollbar,#ap27 .detail::-webkit-scrollbar,#ap27 .scrollchoices::-webkit-scrollbar,#ap27 .sheet::-webkit-scrollbar{display:none}\n#ap27 .favrow{display:flex;gap:4px;margin:0 -4px;padding:2px 0;scroll-snap-type:x proximity}\n#ap27 .person{flex-direction:column;gap:8px;width:calc((100% - 16px)/5);min-width:60px;font-size:12px;font-weight:600;scroll-snap-align:start}\n#ap27 .person>span:last-child{max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}\n#ap27 .avatar{display:grid;place-items:center;flex:none;width:47px;height:47px;border-radius:50%;position:relative;background:linear-gradient(140deg,#514238,#342732 70%);font-size:19px;color:var(--gold);font-weight:700;box-shadow:inset 0 0 0 1px #ffffff17}\n#ap27 .photo{background-image:var(--people);background-size:301% 301%;background-position:var(--x) var(--y);background-repeat:no-repeat}\n#ap27 .avatar i,#ap27 .where i{display:block;width:8px;height:8px;background:#868292;border-radius:50%}\n#ap27 .avatar i{position:absolute;bottom:0;right:0;width:13px;height:13px;border:2.5px solid var(--base)}\n#ap27 .avatar .online,#ap27 .where .online{background:var(--jade)}\n#ap27 .avatar .telegram,#ap27 .avatar .native{background:#a5a1b3}\n#ap27 .person .avatar{width:56px;height:56px}\n#ap27 .person .add{background:#211c1c;box-shadow:inset 0 0 0 1px #e1bb7944}\n#ap27 .priority{padding:15px 16px;gap:14px;border:1px solid #d5b67740;border-radius:25px;background:linear-gradient(115deg,#362b28,#201d23);margin:7px 0 17px;text-align:left}\n#ap27 .priority>span:nth-child(2){flex:1;display:grid;gap:3px}\n#ap27 .priority .avatar{width:56px;height:56px}\n#ap27 .priority strong{font-size:22px;letter-spacing:-.65px}\n#ap27 .priority small{font-size:13px;color:var(--gold)}\n#ap27 .priority>i,#ap27 .dialnow i,#ap27 .tel:before,#ap27 .vbtn:before,#ap27 .round i,#ap27 .check:before{display:grid;place-items:center;width:44px;height:44px;border-radius:50%;background:#272631;color:var(--light)}\n#ap27 .priority>i,#ap27 .dialnow i{background:linear-gradient(150deg,#ffe4aa,#e0b56d);color:#322211}\n#ap27 .segments{display:flex;position:relative;align-items:center;flex:none;background:#1b1a22;border-radius:24px;height:46px;padding:4px;box-shadow:inset 0 0 0 1px var(--line)}\n#ap27 .segments button{position:relative;flex:1;height:100%;border-radius:24px;color:var(--muted);font-weight:650;font-size:14px}\n#ap27 .segments i{position:absolute;left:4px;top:4px;width:calc(50% - 4px);bottom:4px;background:linear-gradient(155deg,#45424e,#34313f);border-radius:22px;box-shadow:0 2px 5px #0002,inset 0 1px 1px #ffffff29}\n#ap27 .segments.right i{left:50%}\n#ap27 .segments .chosen{color:var(--light)}\n#ap27 .nmiss:not(:empty),#ap27 .badge{background:#49232e;color:#ff9798;font-size:12px;min-width:20px;padding:2px 5px;font-weight:750;border-radius:20px}\n#ap27 .feed{flex:1;margin:6px calc(-1*var(--u)) 0;padding:0 var(--u) 110px}\n#ap27 .feed h3,#ap27 .personpage h3,#ap27 .scrollchoices h3{padding:16px 0 5px;text-transform:uppercase;letter-spacing:1.25px;font-size:11px;font-weight:740}\n#ap27 .row{display:flex;align-items:center;min-height:73px;position:relative;gap:0}\n#ap27 .row+.row:before{content:\"\";height:1px;background:var(--line);position:absolute;top:0;left:60px;right:0}\n#ap27 .row:has(+h3){margin-bottom:5px}\n#ap27 .row.focusrow{background:#292530;border-radius:17px}\n#ap27 .personrow{display:flex;align-items:center;justify-content:flex-start;gap:12px;flex:1;text-align:left;min-height:71px}\n#ap27 .who{flex:1;display:grid;gap:5px}\n#ap27 .who span,#ap27 .who small{display:flex;align-items:center;gap:5px}\n#ap27 .who span{font-size:16px;letter-spacing:-.33px}\n#ap27 .who small{font-size:12.5px;line-height:1.3}\n#ap27 .who span b{font-size:12px;color:var(--muted)}\n#ap27 .who span small{color:var(--gold);font-size:11px}\n#ap27 .who small svg{color:#c3bfce}\n#ap27 .personrow time{font-size:13px;color:var(--muted);padding-right:7px}\n#ap27 .miss .who strong,#ap27 .miss .who small,#ap27 .miss .who svg,#ap27 .miss .who span b,#ap27 .miss time,#ap27 .event.miss{color:var(--red)}\n#ap27 .tel,#ap27 .vbtn,#ap27 .check{position:relative}\n#ap27 .tel:before,#ap27 .vbtn:before,#ap27 .check:before{content:\"\";position:absolute;width:37px;height:37px;background:#23212b;box-shadow:inset 0 0 0 1px #fff1}\n#ap27 .tel:before{background:#19332d;box-shadow:inset 0 0 0 1px #b4fbe710}\n#ap27 .tel{color:#7fe0b8}\n#ap27 .tel svg,#ap27 .vbtn svg,#ap27 .check svg{position:relative}\n#ap27 .vbtn{color:#d9d3e2}\n#ap27 .tel.unavailable:before,#ap27 .check:before{background:#24232b}\n#ap27 .tel.unavailable{color:#b4adbc}\n#ap27 .check.chosen:before{background:var(--gold)}\n#ap27 .check.chosen{color:#251d14}\n#ap27 .dock{position:absolute;bottom:var(--pad);left:var(--u);right:var(--u);display:flex;height:70px;align-items:center;padding:0 13px;border-radius:36px;background:linear-gradient(145deg,#24232e,#1c1b24);box-shadow:0 0 0 1px #ffffff21,inset 0 1px 0 #ffffff17,0 10px 24px #0006}\n#ap27 .dock button{flex:1;flex-direction:column;font-size:11px;font-weight:670;gap:4px;color:#afacbe;height:64px;position:relative}\n#ap27 .dock button.chosen{color:var(--gold)}\n#ap27 .dock .dialnow{color:var(--light);transform:translateY(-5px)}\n#ap27 .dialnow i{box-shadow:0 3px 14px #110c0677}\n#ap27 .dock .badge{position:absolute;top:2px;left:55%;font-size:10px;background:#ea605f;color:white}\n#ap27 .empty,#ap27 .landing{display:flex;align-items:center;flex-direction:column;justify-content:center;text-align:center;gap:15px}\n#ap27 .empty{height:80%;color:#dbd8df;min-height:152px}\n#ap27 .empty>span,#ap27 .landing>svg{display:grid;place-items:center;width:76px;height:76px;border-radius:50%;color:var(--gold);background:#292328;box-shadow:0 0 0 8px #f4cb8110}\n#ap27 .landing{flex:1}\n#ap27 .landing>svg{padding:20px}\n#ap27 .logohead{height:64px}\n#ap27 .homelabel{font-size:12px;letter-spacing:3px;color:#b8adbd}\n#ap27 .sim{margin-bottom:45px;padding:14px;color:#c3bacb}\n#ap27 .skel{height:48px;margin:24px 0;border-radius:16px;background:linear-gradient(110deg,#191821 25%,#292833 45%,#191821 65%);background-size:230% 100%;animation:apShine 1.8s linear infinite}\n#ap27 .detail{display:block;z-index:2;background:radial-gradient(88% 50% at 45% 0%,#3b2b26,transparent),var(--base)}\n#ap27 .personpage{display:block;height:auto;padding-bottom:60px}\n#ap27 .identity{display:flex;flex-direction:column;align-items:center;text-align:center;gap:7px;padding:20px 0 26px}\n#ap27 .identity .avatar{width:118px;height:118px;box-shadow:0 0 0 4px #18121b,0 0 0 5px #ad8e5e;margin-bottom:13px;font-size:44px}\n#ap27 .where{display:flex;align-items:center;gap:7px}\n#ap27 .contactactions,#ap27 .choosebar{gap:10px}\n#ap27 .fill,#ap27 .alt,#ap27 .pin,#ap27 .option{min-height:50px;border-radius:17px;padding:0 15px;font-size:15px;font-weight:700;background:#2c2935}\n#ap27 .fill,#ap27 .alt{flex:1;max-height:54px}\n#ap27 .fill{color:#2c2011;background:linear-gradient(145deg,#ffe5af,#e5b872)}\n#ap27 .pin{width:100%;margin-top:14px;justify-content:start;color:#eee8df;gap:11px;background:#211f29}\n#ap27 .switch{margin-left:auto;background:#45434e;width:44px;border-radius:20px;padding:3px}\n#ap27 .switch:before{content:\"\";display:block;width:20px;height:20px;background:#fff;border-radius:50%}\n#ap27 .switch.on{background:#3dae83}\n#ap27 .switch.on:before{transform:translateX(18px)}\n#ap27 .event{display:flex;align-items:center;gap:11px;font-size:14px;min-height:54px;border-bottom:1px solid var(--line)}\n#ap27 .event b{margin-left:auto}\n\n#ap27 .compact{pointer-events:none;z-index:4}\n#ap27 .compact button,#ap27 .miniline{pointer-events:auto}\n#ap27 .miniline{position:absolute;inset:5px 12px auto;height:50px;display:flex;align-items:center;padding:0 4px 0 15px;border-radius:26px;background:linear-gradient(125deg,#174538,#11523e);box-shadow:inset 0 1px 0 #b5ffe740,0 6px 15px #0001}\n#ap27 .miniline.waiting{background:#35313f}\n#ap27 .miniline.disconnected{background:#642e38}\n#ap27 .miniline .backcall{flex:1;justify-content:space-between;font-size:14px;min-height:44px;font-weight:690}\n#ap27 .backcall>span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:38%}\n#ap27 .miniArt{width:26%;height:28px;max-width:100px;flex-shrink:1}\n#ap27 .mend{background:#e94750;width:40px;height:40px}\n#ap27 .miniline .off{color:#ffbdb8}\n#ap27 .session{z-index:5;overflow:hidden}\n#ap27 .full{display:flex;flex-direction:column;overflow:hidden;background:radial-gradient(110% 71% at 45% 28%,#4c352a 0%,#2c2120 34%,#18151c 66%,transparent 100%),linear-gradient(155deg,#211d24,#110f17 60%,#171723);--top:22px;--low:33px}\n#ap27 .callnav{padding:10px var(--u);height:68px;position:relative;z-index:1}\n#ap27 .keys{display:flex;align-items:center;gap:6px;border-radius:24px;padding:0 13px;min-height:42px;font-size:17px;background:#1a171bd9;color:#f3d9aa;box-shadow:inset 0 1px 0 #ffe2b421,inset 0 0 0 1px #fff1;justify-self:center}\n#ap27 .keys svg{margin-right:2px}\n#ap27 .keys span,#ap27 .keydetail span{font-family:\"Apple Color Emoji\",\"Noto Color Emoji\",sans-serif}\n#ap27 .surface{flex:1;position:relative;min-height:0;display:flex;align-items:center;justify-content:center;flex-direction:column;touch-action:none}\n#ap27 .portrait{width:100%;height:min(53%,395px);display:grid;place-items:center;position:relative;container-type:size}\n#ap27 .voiceArt{width:100%;height:100%;position:absolute;inset:0;pointer-events:none}\n#ap27 .portrait .avatar{width:min(42cqw,55cqh,206px);height:auto;aspect-ratio:1;box-shadow:0 0 0 4px #251d1f,0 0 0 5px #f8d898ad,0 0 44px #ebb65725;font-size:46px}\n#ap27 .ring .portrait .avatar,#ap27 .dial .portrait .avatar{animation:apPulse 2.8s ease-in-out infinite}\n#ap27 .callingname{position:relative;text-align:center;display:flex;align-items:center;flex-direction:column;gap:7px;max-width:95%;padding:5px 0 21px}\n#ap27 .callingname h2{font-size:clamp(29px,8cqw,39px);line-height:1.15;letter-spacing:-1.43px}\n#ap27 .callingname p{font-size:16px;line-height:1.4;color:#c9bdbe}\n#ap27 .calling,#ap27 .elapsed{font-size:17px;font-weight:650;letter-spacing:-.25px;color:var(--gold);margin-top:7px;display:flex;align-items:center;gap:9px}\n#ap27 .elapsed{min-width:100px;justify-content:center}\n#ap27 .signal{height:14px;display:flex;align-items:end;gap:2px;color:var(--jade)}\n#ap27 .signal i{width:3.1px;height:28%;border-radius:1px;background:currentColor}\n#ap27 .signal i:nth-child(2){height:52%}\n#ap27 .signal i:nth-child(3){height:76%}\n#ap27 .signal i:nth-child(4){height:100%}\n#ap27 .signal.weak,#ap27 .signal.lost{color:var(--red)}\n#ap27 .signal.weak i:not(:first-child),#ap27 .signal.lost i{background:#67616b}\n#ap27 .bottomcall{z-index:1;position:relative;width:100%;align-self:center;display:flex;align-items:center;flex-direction:column;gap:10px;padding:0 12px var(--low)}\n#ap27 .alerts{display:flex;align-items:center;gap:6px;flex-direction:column;position:absolute;bottom:calc(100% + 17px);max-width:95%}\n#ap27 .alerts>*,#ap27 .camDot,#ap27 .myonly{font-size:13px;font-weight:660;display:flex;align-items:center;gap:6px;padding:9px 14px;border-radius:28px;background:#25232d;color:#f6eeed;box-shadow:0 0 0 1px #ffffff18}\n#ap27 .alerts .errorchip{background:#49232e;color:#ffc1bf;min-height:44px}\n#ap27 .deck{width:min(100%,480px);background:linear-gradient(140deg,#2c2934,#211e29 75%);box-shadow:inset 0 1px 0 #ffffff25,inset 0 0 0 1px #ffffff0f,0 12px 30px #0003;padding:17px 6px 16px;display:flex;justify-content:space-around;align-items:start;border-radius:38px;--size:clamp(57px,15cqw,68px)}\n#ap27 .round{flex:1;flex-direction:column;align-items:center;gap:9px;font-size:12px;line-height:1.2;font-weight:600;letter-spacing:-.28px;position:relative}\n#ap27 .round i{width:var(--size);height:var(--size);box-shadow:inset 0 1px 0 #ffffff24,inset 0 0 0 1px #ffffff0e;background:linear-gradient(140deg,#494651,#393643);transition:transform .28s,box-shadow .3s}\n#ap27 .round:active i{transform:scale(.91)}\n#ap27 .round.white i,#ap27 .round.active i{background:#f9f6f1;color:#181720}\n#ap27 .round.locked i{background:#332f39;color:#b1aab8}\n#ap27 .round.red i{background:linear-gradient(150deg,#ff716d,#dc363f);color:#fff}\n\n#ap27 .round.green i{background:linear-gradient(135deg,#52dc96,#20ae6b);color:white}\n#ap27 .n5{--size:clamp(44px,13cqw,63px)}\n#ap27 .n5 .round{font-size:11.5px}\n#ap27 .n5 .round:last-child span{letter-spacing:-.45px}\n#ap27 .round.pending svg{animation:apSpin 1s linear infinite}\n#ap27 .inways{display:flex;flex-direction:column;align-items:center;gap:25px;padding-bottom:8px;width:min(100%,390px)}\n#ap27 .msg{background:#34313d;color:#f4efe9;padding:0 17px;height:44px;border-radius:25px;font-size:14px;font-weight:620;box-shadow:inset 0 1px 0 #ffffff17}\n#ap27 .answers{display:flex;width:100%;justify-content:space-around;--size:76px}\n#ap27 .answers .round{font-size:14px;flex:none;width:110px}\n#ap27 .answers svg{width:32px;height:32px}\n#ap27 .slider{display:flex;background:linear-gradient(120deg,#444049,#292631);width:90%;height:74px;border-radius:52px;padding:6px;position:relative;align-items:center;box-shadow:inset 0 1px 0 #ffffff3b}\n#ap27 .slider>div{position:absolute;inset:0 9px 0 52px;font-weight:650;font-size:16px;display:flex;align-items:center;gap:4px;justify-content:center}\n#ap27 .slider>div svg{animation:apArrow 1.65s ease infinite}\n#ap27 .grab{background:#32c980;width:62px;height:62px;touch-action:none;position:relative;border-radius:50%}\n#ap27 .decline{margin:-12px 0 0;color:#ff9591;font-size:16px;font-weight:680;min-height:44px}\n#ap27 .hasvideo .callnav{z-index:3}\n#ap27 .film{pointer-events:none;background:#191720}\n#ap27 .stream{overflow:hidden;container-type:size;display:grid;place-content:center}\n#ap27 .stream .photo{width:max(100cqw,100cqh);height:max(100cqw,100cqh);background-position:var(--x) var(--y);transform:scale(1.008)}\n#ap27 .room{position:absolute;inset:0;background:var(--supply) center center/cover}\n#ap27 .shade{background:linear-gradient(#0b0910b3,transparent 28%,transparent 61%,#0b0910c9)}\n#ap27 .overlayVideo{align-items:flex-start;display:flex;justify-content:space-between;align-self:stretch;position:absolute;top:3px;left:var(--u);right:var(--u)}\n#ap27 .videoname{background:#15131bd9;display:flex;align-items:center;gap:8px;padding:6px 15px 6px 7px;border-radius:30px}\n#ap27 .videoname .avatar{width:38px;height:38px}\n#ap27 .videoname b{display:block;font-size:15px;overflow:hidden;max-width:34cqw;white-space:nowrap;text-overflow:ellipsis}\n#ap27 .videoname .elapsed{font-size:12px;justify-content:flex-start;min-width:0;margin:3px 0 0;gap:5px}\n#ap27 .videoname .signal{height:10px}\n#ap27 .videoname .signal i{width:2px}\n#ap27 .vt{display:flex;gap:9px}\n\n#ap27 .floatpip,#ap27 .tinyvideo{width:clamp(88px,26cqw,164px);aspect-ratio:3/4;border-radius:21px;overflow:hidden;touch-action:none;position:absolute;box-shadow:0 0 0 1.5px #ffffff82,0 5px 24px #0006;isolation:isolate;z-index:2;background:#26222e}\n#ap27 .floatpip svg,#ap27 .tinyvideo svg{position:absolute;right:9px;bottom:10px;filter:drop-shadow(0 1px 4px #000)}\n#ap27 .tinyvideo{width:clamp(106px,31cqw,195px)}\n#ap27 .tinyvideo>i{background:var(--jade);width:9px;height:9px;border-radius:50%;position:absolute;left:10px;top:10px}\n#ap27 .tr,#ap27 .br{right:var(--u)}\n#ap27 .tl,#ap27 .bl{left:var(--u)}\n#ap27 .tr,#ap27 .tl{top:72px}\n#ap27 .bl,#ap27 .br{bottom:53px}\n#ap27 .tinyvideo.bl,#ap27 .tinyvideo.br{bottom:104px}\n#ap27 .tinyvideo.tr,#ap27 .tinyvideo.tl{top:128px}\n#ap27 .camDot,#ap27 .myonly{background:#111016e3;padding:6px 11px;font-size:12px}\n#ap27 .camDot{color:#9ffad1}\n#ap27 .myonly{position:absolute;top:70px;left:var(--u)}\n#ap27 .lamp{pointer-events:none;opacity:var(--power);box-shadow:inset 0 0 var(--reach,28px) calc(var(--reach,28px)*.48) #fff2d6;z-index:2}\n#ap27 .layers{display:none;pointer-events:none;z-index:11}\n#ap27 .layers.showing{display:flex;pointer-events:auto;align-items:flex-end;justify-content:center;padding:0 10px 15px}\n#ap27 .scrim{background:#05040aaa}\n#ap27 .sheet{display:flex;flex-direction:column;gap:8px;position:relative;width:min(100%,460px);max-height:92%;background:linear-gradient(148deg,#2d2933,#1b1a24 75%);box-shadow:inset 0 1px 0 #ffffff37,0 0 0 1px #ffffff1a,0 10px 45px #0006;border-radius:31px;padding:15px 17px 18px}\n#ap27 .sheetTitle{display:flex;align-items:center;justify-content:space-between;flex:none;margin:0 0 5px 5px}\n#ap27 .sheetTitle h2{font-size:21px;letter-spacing:-.68px}\n#ap27 .option{background:#17161f;margin:0;gap:11px;text-align:left;min-height:57px}\n#ap27 .option span{flex:1}\n#ap27 .option svg:first-child,#ap27 .option.selected svg{color:var(--gold)}\n#ap27 .option svg:last-child{color:#bab4c0}\n#ap27 .sheet.tall{height:88%}\n#ap27 .scrollchoices{flex:1}\n#ap27 .sheet>button{flex:none}\n#ap27 .sheet p{font-size:14px;line-height:1.55;padding:8px 4px 14px;color:#c1bbc9}\n#ap27 .layers.keyslayer{align-items:center;padding:0 20px}\n#ap27 .sheet.keys{font-size:inherit;color:var(--light)}\n#ap27 .sheet.keys>.sheetTitle{align-self:stretch}\n#ap27 .sheet.keys>button{align-self:stretch}\n#ap27 .keydetail{display:flex;justify-content:space-between;gap:6px;width:100%}\n#ap27 .keydetail span{display:grid;place-items:center;background:#17161f;border-radius:20px;aspect-ratio:1;flex:1;font-size:clamp(28px,8cqw,43px);animation:apIn .34s cubic-bezier(.15,.83,.3,1) both}\n#ap27 .keydetail span:nth-child(2){animation-delay:55ms}\n#ap27 .keydetail span:nth-child(3){animation-delay:110ms}\n#ap27 .keydetail span:nth-child(4){animation-delay:165ms}\n#ap27 .notice{max-width:94%;width:max-content;position:absolute;z-index:14;top:14%;left:50%;transform:translate(-50%,-10px);box-shadow:0 0 0 1px #ffffff24,0 8px 22px #0003;background:#322e39;color:#ffedd2;border-radius:21px;padding:12px 17px;opacity:0;pointer-events:none;font-size:14px;font-weight:640;transition:opacity .2s,transform .28s;text-align:center}\n#ap27 .notice.up{opacity:1;transform:translate(-50%,0)}\n#ap27 .tablet .rail{width:clamp(384px,36%,500px);border-right:1px solid var(--line);--u:24px}\n#ap27 .tablet .session,#ap27 .tablet .detail{left:clamp(384px,36%,500px)}\n#ap27 .tablet .personpage{max-width:550px;margin:auto}\n#ap27 .tablet .portrait{height:min(60%,448px)}\n#ap27 .tablet .callnav{padding-inline:29px;height:89px}\n#ap27 .tablet .bottomcall{--low:48px}\n#ap27 .tablet .full{background-color:#17151e}\n#ap27 .tablet .layers.showing{align-items:center}\n#ap27 .tablet .sheet.tall{height:min(90%,880px)}\n#ap27 .tablet .feed{padding-bottom:130px}\n#ap27 .tablet .detail .identity{padding-top:45px}\n#ap27 .short .callnav{height:54px;padding-top:6px;padding-bottom:3px}\n#ap27 .short .system{height:31px}\n#ap27 .short.tg .system{height:100px}\n#ap27 .short .bottomcall{--low:19px}\n#ap27 .short .callingname{padding:0 0 19px;gap:3px}\n#ap27 .short .callingname h2{font-size:26px}\n#ap27 .short .callingname p,#ap27 .short .elapsed,#ap27 .short .calling{font-size:14px;margin-top:3px}\n#ap27 .short .portrait{height:48%}\n#ap27 .short .inways{gap:14px}\n#ap27 .short .deck{padding:10px 3px;border-radius:28px}\n#ap27 .short .round{gap:7px;font-size:11px}\n#ap27 .short .title{padding-block:3px}\n#ap27 .short .favhead{margin-bottom:2px}\n#ap27 .short .pins{padding-bottom:10px}\n#ap27 .short .row,#ap27 .short .personrow{min-height:62px}\n#ap27 .short .alerts{bottom:calc(100% + 4px)}\n#ap27 .short .answers{--size:60px}\n#ap27 .short .slider{height:65px}\n#ap27 .short .grab{height:54px;width:54px}\n#ap27 .short .floatpip{max-height:36%;width:auto;height:36%}\n#ap27 .narrow .n5 .round{font-size:10px}\n#ap27 .narrow .n5{padding-inline:2px}\n#ap27 .narrow .round svg{height:22px}\n#ap27 .narrow .bottomcall{padding-inline:6px}\n#ap27 .narrow .personrow{gap:8px}\n#ap27 .narrow .personrow .avatar{width:39px;height:39px}\n#ap27 .narrow .who span{font-size:14px}\n#ap27 .narrow .personrow time{font-size:12px;padding-right:2px}\n#ap27 .narrow .row>.ic{width:42px}\n#ap27 .narrow .person .avatar{width:47px;height:47px}\n#ap27 .narrow .person{min-width:54px;font-size:11px}\n#ap27 .narrow .segments button{font-size:12px;gap:4px}\n#ap27 .narrow .dock{height:62px}\n#ap27 .narrow .segments{height:42px}\n#ap27 .narrow .title h1{font-size:25px}\n#ap27 .narrow .keys{gap:4px;padding-inline:11px}\n#ap27 .narrow .vt{gap:3px}\n#ap27 .narrow .title .ic{width:41px}\n#ap27 .narrow .keys span{font-size:16px}\n#ap27 .narrow .sheet{padding:12px}\n#ap27 .narrow .option{font-size:14px}\n#ap27 .narrow .backcall{font-size:13px}\n#ap27 .narrow .miniline{padding-left:10px}\n#ap27 .narrow .backcall .miniArt{width:16%}\n#ap27 .narrow .inways{padding-bottom:0}\n#ap27 .narrow .slider>div{font-size:14px}\n#ap27 .narrow .slider{width:97%}\n#ap27 .narrow .dialnow i{width:40px;height:40px}\n\n#ap27 .incall.ios .system,#ap27 .incall.android .system{background:linear-gradient(180deg,#1e191d,#281f21)}\n#ap27 .full{background:radial-gradient(100% 50% at 46% 37%,#493227 0%,#2d2222 45%,transparent 99%),linear-gradient(180deg,#281f21,#121117 73%,#171620)}\n#ap27 .filled svg{fill:currentColor}\n#ap27 .rail:has(.vbtn) .islog:not(:has(.vbtn)) .personrow{margin-right:44px}\n#ap27 .narrow .rail:has(.vbtn) .islog:not(:has(.vbtn)) .personrow{margin-right:42px}\n#ap27 .row .personrow{overflow:hidden}\n#ap27 .islog .who span strong{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n#ap27 .who small{flex-wrap:wrap}\n#ap27 .islog .who small{flex-wrap:nowrap;white-space:nowrap}\n#ap27 .dock{z-index:2}\n#ap27 .title h1{font-weight:725;letter-spacing:-1.1px}\n#ap27 .deck{padding-block:18px;border-radius:39px}\n#ap27 .round{font-size:12px;font-weight:625}\n#ap27 .n5 .round:last-child span{letter-spacing:-.24px}\n#ap27 .n5 .round{font-size:12px}\n#ap27 .device.narrow .n5 .round{font-size:10px}\n#ap27 .round.active i,#ap27 .round.white i{box-shadow:0 2px 6px #0001}\n#ap27 .round.active[data-a=driver] i{background:#ffdfa8;color:#2e2315}\n#ap27 .round.active[data-a=driver] i:after{content:'';display:block;width:9px;height:9px;border-radius:50%;background:#60ddaa;border:2px solid #25222b;position:absolute;top:3px;right:13%}\n#ap27 .rail .title .plain:last-child svg{color:var(--gold)}\n#ap27 .favhead{margin-bottom:10px}\n#ap27 .hasmini .compact .tinyvideo{width:clamp(98px,29cqw,181px)}\n#ap27 .layers .sheet.keys{background:linear-gradient(140deg,#332f38,#1d1b25);padding:17px;border-radius:29px}\n#ap27 .tablet .session .alerts{bottom:calc(100% + 6px)}\n#ap27 .backline,#ap27 .callnav{grid-template-columns:44px 1fr 44px}\n#ap27 .personpage .contactactions button{min-width:0}\n#ap27 .device.narrow .contactactions button{font-size:14px}\n#ap27 .device.narrow .title{gap:0}\n#ap27 .launch .fill,#ap27 .launch .alt{flex:none;padding-inline:25px}\n#ap27 .favrow,#ap27 .feed{scroll-padding-bottom:100px}\n#ap27 .sheet .scrollchoices .row .personrow{margin-right:0}\n#ap27 .system>div .signal i{background:#faf9f0}\n\n#ap27 .device{--rim:inset 0 1px 0 #ffffff58,inset 0 -1px 0 #fff2,inset 1px 0 0 #fff2,inset -1px 0 0 #ffffff14,0 6px 21px #0002;--frost:linear-gradient(143deg,#ffffff21,#ffffff08 48%,#ffffff15),#24232d85}\n#ap27 .callnav .keys,#ap27 .glass,#ap27 .dock,#ap27 .deck,#ap27 .segments,#ap27 .msg,#ap27 .slider,#ap27 .videoname{background:var(--frost);box-shadow:var(--rim);-webkit-backdrop-filter:blur(19px) saturate(155%);backdrop-filter:blur(19px) saturate(155%)}\n#ap27 .callnav .keys{gap:4px;padding:0 12px;border-radius:26px;height:44px;background:linear-gradient(130deg,#ffffff12,#ffffff08),#16131a88}\n#ap27 .callnav .keys>svg{margin-right:3px}\n#ap27 .hasvideo .callnav .keys,#ap27 .hasvideo .glass{background-color:#16141cd6}\n#ap27 .keys .roller{width:24px;height:25px;line-height:25px;font-size:19px;display:block;position:relative;overflow:visible;text-align:center;perspective:96px}\n#ap27 .keys .roller b,#ap27 .keys .roller em{display:block;font:inherit;width:100%;height:100%;position:absolute;inset:0;pointer-events:none;transform-origin:center}\n#ap27 .keys .roller em{opacity:0}\n#ap27 .keyslayer .scrim{backdrop-filter:blur(11px) saturate(120%);-webkit-backdrop-filter:blur(11px) saturate(120%);background:#07070ea3}\n#ap27 .keydetail{gap:10px;padding:3px 4px;justify-content:space-evenly}\n#ap27 .keydetail span{background:none;display:block;font-size:clamp(34px,10.3cqw,52px);height:1.3em;width:1.3em;line-height:1.3;text-align:center;animation:none;flex:none}\n#ap27 .sheet.keys p{color:#e3dee4;font-size:15px;line-height:1.48;text-align:center;font-weight:510;padding:2px 3px}\n#ap27 .device .deck{width:min(96%,380px);padding:11px 12px;border-radius:58px;align-items:center;justify-content:space-between;gap:8px;--size:clamp(56px,15.2cqw,68px);background:linear-gradient(139deg,#ffffff17,#ffffff02 48%,#ffffff0c),#48465157}\n#ap27 .device .deck.n3{width:min(83%,302px)}\n#ap27 .device .deck.n2{width:min(61%,212px)}\n#ap27 .device .deck .round{flex:none}\n#ap27 .deck .round>span{display:none}\n#ap27 .deck .round i{background:linear-gradient(150deg,#ffffff14,#ffffff05),#ffffff16;box-shadow:inset 0 1px 0 #ffffff40,inset 0 -1px 0 #ffffff1a,0 1px 3px #0002;position:relative}\n#ap27 .deck .round i>svg:first-child{width:44%;height:44%;stroke-width:1.95}\n#ap27 .deck .round .i-Phone,#ap27 .deck .round .i-Video,#ap27 .deck .round .i-Volume2,#ap27 .answers .i-Phone,#ap27 .mend .i-Phone,#ap27 .backcall .i-Phone,#ap27 .grab .i-Phone{fill:currentColor;stroke-width:1.6}\n#ap27 .deck .i-ChevronDown{position:absolute;right:4px;top:7px;stroke-width:2.4}\n#ap27 .deck .round.red i{background:linear-gradient(155deg,#ff695d,#ff393f 65%,#f13640);box-shadow:inset 0 1px 0 #ffffff7d,0 2px 12px #fa282a21}\n#ap27 .deck .round.white i,#ap27 .deck .round.active i{background:#f9f8f6;box-shadow:inset 0 1px 0 #fff,0 1px 5px #0002}\n#ap27 .deck .round.locked i{background:#ffffff10;color:#ccc6d2}\n#ap27 .hasvideo .deck{background-color:#17151e96}\n#ap27 .camActive:after{content:\"\";position:absolute;background:var(--jade);width:9px;height:9px;border-radius:50%;right:0;top:0;box-shadow:0 0 0 2px #302c35}\n#ap27 .camActive{position:relative}\n#ap27 .full:not(.hasvideo):has(.alerts:not(:empty)) .surface{margin-bottom:48px}\n#ap27 .viewer .full{--low:25px}\n#ap27 .title button:last-child{margin:0}\n#ap27 .device .title .plain:last-child svg{color:#efeae5}\n#ap27 .device .segments{background:#212029cc;box-shadow:inset 0 0 0 1px #ffffff12}\n#ap27 .device .segments i,#ap27 .dock .lens{border-radius:100px;background:linear-gradient(140deg,#ffffff28,#ffffff0b 50%,#ffffff10),#a49eae20;box-shadow:inset 0 1px 0 #ffffff57,inset 0 -1px 0 #ffffff20,inset 1px 0 0 #ffffff15,0 2px 6px #0003}\n#ap27 .device .dock{width:min(84%,358px);left:50%;transform:translateX(-50%);right:auto;padding:5px;height:69px;gap:0;bottom:calc(var(--pad) + 2px);background:linear-gradient(165deg,#ffffff1a,#ffffff03 46%,#ffffff0d),#201f2994}\n#ap27 .device .dock button{height:59px;font-size:11.5px;line-height:1.22;gap:3px;font-weight:640;color:#e6e3eb;border-radius:34px}\n#ap27 .dock .lens{position:absolute;left:5px;top:5px;bottom:5px;width:calc(50% - 5px)}\n#ap27 .dock.second .lens{left:50%}\n#ap27 .device .dock button.chosen{color:#ffdc99}\n#ap27 .dock button:active{scale:.94}\n#ap27 .dock .badge{top:0;left:55%;box-shadow:0 0 0 2px #383742;min-width:16px}\n#ap27 .person{position:relative}\n#ap27 .quickbadge{position:absolute;right:calc(50% - 28px);top:-1px;width:19px;height:19px;border-radius:50%;background:#ffda92;color:#3b2509;border:2px solid #131119;display:grid;place-items:center}\n#ap27 .quickbadge svg{fill:currentColor}\n#ap27 .narrow .quickbadge{right:calc(50% - 25px)}\n#ap27 .search{border-radius:25px;box-shadow:inset 0 1px 0 #ffffff26;background:#26252e}\n#ap27 .search input:focus-visible{outline:none}\n#ap27 .search:focus-within{box-shadow:inset 0 0 0 1px #ffd8926b}\n#ap27 .device[data-bar=active]{--wave:#14674e}\n#ap27 .device[data-bar=waiting]{--wave:#4c4e5e}\n#ap27 .device[data-bar=lost]{--wave:#9b3949}\n#ap27 .device:has(.hasmini) .system{background:var(--wave)}\n#ap27 .device .miniline{position:absolute;inset:0 0 auto;width:100%;height:48px;border-radius:0;padding:0 15px 3px;box-shadow:none;isolation:isolate;justify-content:center;align-items:center;background:var(--wave)}\n#ap27 .device .miniArt{position:absolute;width:100%;left:0;max-width:none;bottom:-16px;height:28px;display:block;z-index:-1;pointer-events:none}\n#ap27 .miniline .backcall{justify-content:center;font-size:15px;letter-spacing:-.15px;gap:8px;height:44px}\n#ap27 .miniline .backcall time{font-weight:730}\n#ap27 .miniline .backcall b{font-size:15px}\n#ap27 .hasmini{--lift:62px}\n#ap27 .backcall .i-Phone{display:block}\n#ap27 .device .miniline.waiting .backcall{font-size:13px}\n#ap27 .narrow .miniline.waiting .backcall>svg{display:none}\n#ap27 .tablet .miniline .ic{position:absolute;left:26px}\n#ap27 .tablet .miniline .mend{left:auto;right:26px}\n#ap27 .tablet .miniline .backcall{max-width:520px}\n#ap27 .device .ic:active,#ap27 .device .deck button:active{scale:.9}\n#ap27 .tg:has(.hasmini) .system{height:62px;padding:4px 14px}\n#ap27 .lamp{border-radius:0}\n\n#ap27 .device{font-family:-apple-system,BlinkMacSystemFont,\"SF Pro Text\",AmbarMan,sans-serif;letter-spacing:-.17px;-webkit-font-smoothing:antialiased}\n#ap27 .device.android{font-family:Roboto,AmbarMan,sans-serif}\n#ap27 .device .deck,#ap27 .device .dock,#ap27 .device .segments i,#ap27 .device .dock .lens,#ap27 .glass,#ap27 .keys,#ap27 .slider,#ap27 .msg{--glint:28%}\n#ap27 .device .deck:after,#ap27 .device .dock:after,#ap27 .device .dock .lens:after,#ap27 .glass:before,#ap27 .callnav .keys:after,#ap27 .slider:after,#ap27 .msg:after,#ap27 .segments i:after,#ap27 .sheet:not(.keys):before{content:\"\";position:absolute;inset:0;border-radius:inherit;pointer-events:none;padding:1px;background:linear-gradient(146deg,#ffffffad,#ffffff20 var(--glint,29%),transparent 44%,#ffffff13 69%,#ffffff69 93%,#fff2);-webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);-webkit-mask-composite:xor;mask-composite:exclude}\n#ap27 .deck,#ap27 .glass,#ap27 .callnav .keys,#ap27 .msg{position:relative}\n#ap27 .device .deck{background:radial-gradient(closest-side at 0% 40%,#ffffff21,transparent 95%),linear-gradient(138deg,#fff1,transparent 53%,#fff1),#4b485341;box-shadow:inset 0 1px 0 #ffffff17,inset 0 -3px 6px #ffffff06,0 6px 21px #0002}\n#ap27 .device .hasvideo .deck{background:linear-gradient(135deg,#ffffff2b,#ffffff0b 51%,#ffffff1d),#110f148f}\n#ap27 .device .hasvideo .glass.lit{background:#ffde9a;color:#32230b}\n#ap27 .lamp{z-index:0}\n#ap27 .device .camDot{background:#121417bd;border-radius:24px;color:#d4ffea;letter-spacing:.1px}\n#ap27 .device .deck .round.red i>svg:first-child,#ap27 .device .full.ring .round.red i>svg.i-EndCall{width:53%;height:53%}\n#ap27 .device .callnav .keys{border-radius:29px;letter-spacing:0;background:linear-gradient(150deg,#ffffff12,#ffffff06),#17151d47}\n#ap27 .device .hasvideo .callnav .keys{background-color:#16131c99}\n#ap27 .device .glass,#ap27 .device .dock,#ap27 .device .callnav .keys,#ap27 .device .segments i,#ap27 .device .dock .lens{box-shadow:inset 0 1px 0 #ffffff1a,inset 0 -2px 6px #ffffff06,0 6px 21px #0002}\n#ap27 .device .dock{background:linear-gradient(155deg,#ffffff17,#ffffff03 43%,#ffffff0d),#211f2c42;-webkit-backdrop-filter:blur(8px) saturate(175%);backdrop-filter:blur(8px) saturate(175%)}\n#ap27 .device .dock .lens{background:linear-gradient(125deg,#ffffff1c,#ffffff09 48%,#ffffff16),#d2cad61c}\n#ap27 .device .dock .chosen{color:#ffdc99}\n#ap27 .device .dock .chosen .i-UsersRound{fill:currentColor}\n#ap27 .device .title .plain{background:#2b28334d;box-shadow:inset 0 1px 0 #ffffff21,inset 0 0 0 1px #ffffff08}\n#ap27 .device .title{padding-top:7px;gap:8px}\n#ap27 .device.narrow .title{gap:4px}\n#ap27 .device .title .plain:first-child{margin-left:0}\n#ap27 .device .title h1{font-size:clamp(23px,6.8cqw,31px);letter-spacing:-.85px}\n#ap27 .device.narrow .title h1{font-size:22px}\n#ap27 .device .favhead h3{font-size:15px;font-weight:625}\n#ap27 .device .who strong{font-weight:655;letter-spacing:-.24px}\n#ap27 .device .callingname h2{font-weight:700;letter-spacing:-1px}\n#ap27 .device .callingname p{font-weight:480}\n#ap27 .device .sheet:not(.keys){background:linear-gradient(130deg,#ffffff1a,transparent 63%,#ffffff09),#1a1923bd;-webkit-backdrop-filter:blur(28px) saturate(170%);backdrop-filter:blur(28px) saturate(170%);box-shadow:0 12px 45px #0005,inset 0 0 5px #fff1;gap:0;isolation:isolate}\n#ap27 .device .sheet .option{background:none;border-radius:0;font-size:16px;letter-spacing:-.23px;font-weight:550;padding:0 9px;min-height:54px}\n#ap27 .device .option+.option{box-shadow:inset 0 1px 0 #fff2}\n#ap27 .device .sheet .option:active{background:#ffffff16;border-radius:14px}\n#ap27 .sheet .option svg:first-child{color:#f5eef4}\n#ap27 .device .option.selected svg{color:#ffe0a6}\n#ap27 .device .option.selected{color:var(--gold)}\n#ap27 .device .sheet .option>small{font-size:13px;font-weight:560}\n#ap27 .device .sheetTitle .plain{background:#ffffff17}\n#ap27 .device .sheet .alt,#ap27 .device .sheet .fill{border-radius:25px;box-shadow:inset 0 1px 0 #ffffff45}\n#ap27 .device .layers.optionslayer,#ap27 .device .layers.morelayer{align-items:flex-start;justify-content:flex-end;padding:70px var(--u) 0}\n#ap27 .device .layers.optionslayer .sheet,#ap27 .device .layers.morelayer .sheet{width:min(100%,330px);max-height:calc(100% - 15px);border-radius:30px}\n#ap27 .optionslayer .scrim,#ap27 .morelayer .scrim{background:#0609144a}\n#ap27 .device .layers.optionslayer .sheetTitle,#ap27 .device .layers.morelayer .sheetTitle{display:none}\n#ap27 .device .layers.optionslayer .sheet,#ap27 .device .layers.morelayer .sheet{padding:7px 12px}\n#ap27 .device .gridtools svg{stroke-width:1.75}\n#ap27 .device .segments,#ap27 .device .dock{touch-action:pan-y}\n#ap27 .device .segments button{min-height:44px}\n#ap27 .device .dock button{gap:4px}\n#ap27 .device .callnav .glass:active,#ap27 .device .dock button:active{transform:scale(.97)}\n#ap27 .device .miniline{background:linear-gradient(180deg,var(--wave) 0%,var(--wave) 80%,transparent 80%)}\n#ap27 .device .miniArt{height:34px;bottom:-17px}\n#ap27 .device .deck .round:active{scale:.95}\n#ap27 .device .rail .title .ic{width:42px;height:42px}\n#ap27 .device .drawerOpen{padding-bottom:0}\n#ap27 .holder .device .miniline .miniArt{width:100%;height:34px}\n#ap27 .device .hasmini .notice{top:20%}\n#ap27 .device .alerts>div{background:#2e2932d9}\n#ap27 .device .hasvideo .film{background:#292632}\n#ap27 .device .hasvideo .film .noimg{width:100%;height:100%}\n#ap27 .device .stream .photo{filter:saturate(.91)}\n#ap27 .device .nmiss:not(:empty){background:#6e2b34;color:#ffc8c3}\n#ap27 .device .feed{padding-bottom:114px}\n#ap27 .device .search{margin-top:5px}\n\n#ap27 .device .feed{scroll-padding-bottom:104px;mask-image:linear-gradient(#000 calc(100% - 48px),#000b calc(100% - 21px),transparent calc(100% - 3px));-webkit-mask-image:linear-gradient(#000 calc(100% - 48px),#000b calc(100% - 21px),transparent calc(100% - 3px))}\n#ap27 .device .dock button{color:#f5f4fa;text-shadow:0 1px 3px #06060bb0}\n#ap27 .device .dock button.chosen{color:#ffe0a2}\n#ap27 .device .dock button svg{filter:drop-shadow(0 1px 2px #07071090)}\n#ap27 .device .dock,#ap27 .device .segments{user-select:none;-webkit-user-select:none}\n#ap27 .device .dock .lens,#ap27 .device .segments i{pointer-events:none}\n#ap27 .device .dock:active .lens{box-shadow:inset 0 1px 2px #fff3,inset 0 -2px 6px #ffffff12,0 6px 21px #0002}\n#ap27 .device .rail:after{content:\"\";position:absolute;inset:auto 0 0;height:calc(var(--pad) + 77px);background:linear-gradient(90deg,#0c0b11cc,transparent 16%,transparent 84%,#0c0b11cc);mask-image:linear-gradient(transparent,#000 38%);-webkit-mask-image:linear-gradient(transparent,#000 38%);pointer-events:none}\n#ap27 .device .dock{width:min(86%,374px)}\n#ap27 .device .person{-webkit-touch-callout:none;user-select:none;-webkit-user-select:none}\n#ap27 .device .hasvideo .shade{background:linear-gradient(#131017,#0f0c1399 8%,transparent 29%,transparent 62%,#0b0910c9)}\n#ap27 .device.hosted .hasvideo .film{top:0}\n#ap27 .device.tg .hasvideo .film{top:0}\n#ap27 .device.ios:has(.hasvideo) .system,#ap27 .device.android:has(.hasvideo) .system{background:#131017}\n\n#ap27 .device .miniline{padding:0;height:44px}\n#ap27 .device .miniline .backcall{width:100%;height:100%;max-width:none;gap:7px;letter-spacing:-.12px;padding:0 12px 3px;color:#fff;font-size:15px}\n#ap27 .device .miniline .backcall:active{scale:.988}\n#ap27 .device .backcall time{font-weight:570;letter-spacing:.1px}\n#ap27 .device .backcall span{font-weight:620;max-width:60%;text-overflow:ellipsis;overflow:hidden;white-space:nowrap}\n#ap27 .device .miniline .backcall b{opacity:.68}\n#ap27 .device .keyslayer{padding:0 15px}\n#ap27 .device .layers .sheet.keys{width:min(100%,388px);padding:0 0 7%;gap:21px;border:0;border-radius:0;background:none;box-shadow:none;overflow:visible;display:flex;align-items:center;justify-content:center;user-select:none;-webkit-user-select:none}\n#ap27 .device .sheet.keys .keydetail{display:grid;grid-template-columns:repeat(4,1fr);gap:0;justify-items:center;align-items:center;width:100%;padding:0}\n#ap27 .device .sheet.keys .keydetail span{display:grid;place-items:center;line-height:1;height:1.26em;width:1.26em;font-size:clamp(36px,13.2cqw,58px);letter-spacing:0;font-family:\"Apple Color Emoji\",\"Noto Color Emoji\",sans-serif}\n#ap27 .device .sheet.keys p{text-align:center;font-size:clamp(14px,4cqw,16px);font-weight:460;color:#f6f3f5;letter-spacing:-.22px;line-height:1.44;padding:0}\n#ap27 .device .keyslayer .scrim{background:#08080f8a;-webkit-backdrop-filter:blur(23px) saturate(115%);backdrop-filter:blur(23px) saturate(115%)}\n#ap27 .device .hasvideo .bottomcall{transition:opacity .2s}\n\n#ap27 .device .keyslayer{touch-action:none}\n#ap27 .device .lightKey:active{scale:1}\n#ap27 .lightKey.lit .sun{background:#ffefd0ed;color:#362411}\n#ap27 .lightKey:active .sun{transform:scale(.88)}\n#ap27 .lightKey .ticks{display:flex;flex-direction:column;justify-content:space-between;align-items:flex-end;position:absolute;height:var(--travel);width:56px;right:5px;top:calc(50% - var(--travel)*.5);opacity:0;transform-origin:center;transform:translateY(0) scaleY(.02) scaleX(.55);pointer-events:none;transition:opacity .15s,transform .26s cubic-bezier(.34,.05,.38,.95)}\n#ap27 .lightKey .ticks:before{content:\"\";position:absolute;inset:-24px -4px -24px -17px;pointer-events:none;background:radial-gradient(ellipse at 70% 50%,#090911c0,transparent 75%)}\n#ap27 .lightKey .ticks i{display:block;width:48px;height:2px;flex-shrink:0;background:#fff;border-radius:6px;transform-origin:right;box-shadow:0 1px 3px #000c;pointer-events:none}\n#ap27 .lightKey .ticks i.focus{background:#ffe5a8;box-shadow:0 1px 5px #0e0a07,0 0 8px #f4cf8375}\n#ap27 .lightKey.holding .ticks{pointer-events:auto;opacity:1;transform:translateY(var(--anchor)) scale(1);transition:opacity .13s,transform .34s cubic-bezier(.21,1.22,.33,1)}\n#ap27 .lightKey.holding .sun{transform:scale(.44);opacity:0}\n#ap27 .device .hasvideo:has(.holding) .lamp{transition:none}\n#ap27 .device .hasvideo .lamp{transition:opacity .22s}\n\n#ap27 .device .overlayVideo{top:11px;z-index:3;align-items:center}\n#ap27 .device .overlayVideo .videoname{height:50px}\n#ap27 .device .overlayVideo .vt{position:relative;display:flex;align-items:center;justify-content:space-between;width:102px;height:50px;gap:0;flex-shrink:0;padding:3px 4px;isolation:isolate;border-radius:28px}\n#ap27 .device .vt:before{content:\"\";position:absolute;inset:0;border-radius:inherit;background:linear-gradient(147deg,#ffffff17,#ffffff01 52%,#fff1),#17151f7d;box-shadow:inset 0 1px 0 #ffffff65,inset 0 -1px 0 #ffffff23,inset 0 0 0 1px #ffffff19,0 3px 14px #0001;backdrop-filter:blur(16px) saturate(155%);-webkit-backdrop-filter:blur(16px) saturate(155%);transition:opacity .15s,transform .28s cubic-bezier(.2,.82,.22,1);transform-origin:75% 50%;pointer-events:none;z-index:-1}\n#ap27 .device .vt button{width:44px;height:44px;position:relative;border-radius:50%;touch-action:manipulation;transition:opacity .16s,transform .25s,scale .2s}\n#ap27 .device .vt .lightKey{touch-action:none;user-select:none;-webkit-touch-callout:none;-webkit-user-select:none;overflow:visible;--anchor:0px;--travel:190px}\n#ap27 .device .vt .lightKey .sun{width:42px;height:42px;display:grid;place-items:center;border-radius:50%;transition:opacity .15s,background-color .19s,transform .26s cubic-bezier(.15,.83,.3,1)}\n#ap27 .device .vt .torchLens.lit,#ap27 .device .vt .lightKey.lit .sun{background:#ffefd0ed;color:#362411}\n#ap27 .device .vt:has(.holding):before{opacity:0;transform:scale(.35,.8)}\n#ap27 .device .vt:has(.holding) .flipLens{opacity:0;transform:translateX(19px) scale(.5);pointer-events:none;visibility:hidden;transition:opacity .15s,transform .24s,visibility 0s .16s}\n#ap27 .device .hasvideo .callnav [data-a=options]{transition:opacity .16s,transform .27s}\n#ap27 .device .hasvideo:has(.lightKey.holding) .callnav [data-a=options]{opacity:0;transform:translateY(15px) scale(.58);pointer-events:none;visibility:hidden;transition:opacity .15s,transform .24s,visibility 0s .16s}\n#ap27 .device .surface .floatpip{transition:translate .29s cubic-bezier(.19,.89,.26,1)}\n#ap27 .device .surface .floatpip.tr,#ap27 .device .surface .floatpip.tl{top:79px}\n#ap27 .device .surface:has(.lightKey.holding) .floatpip.tr{translate:-66px 0}\n#ap27 .device .surface .myonly{top:80px}\n#ap27 .device .overlayVideo .videoname{max-width:calc(100% - 112px)}\n#ap27 .device .overlayVideo .videoname b{max-width:100%;overflow:hidden}\n#ap27 .device .hasvideo:has(.lightKey.holding) .callnav{pointer-events:none}\n#ap27 .device .hasvideo:has(.lightKey.holding) .callnav button:not([data-a=options]){pointer-events:auto}\n#ap27 .device .lightKey .ticks{right:1px}\n#ap27 .device .full:not(.finished){touch-action:none}\n#ap27 .device .stream.localRear .room{transform:scale(1.63);transform-origin:34% 64%;filter:brightness(calc(1 + .26*var(--beam)))}\n#ap27 .device .stream.localRear:after{content:\"\";position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at 51% 50%,#fff5cf4d,transparent 71%);opacity:var(--beam)}\n#ap27 .device .hasmini .compact .tinyvideo.audioWindow{width:clamp(78px,21cqw,108px);aspect-ratio:1;border-radius:26%;background:radial-gradient(circle,#553b27,#281e1c 58%,#16131b);box-shadow:inset 0 0 0 1px #ffffff38,inset 0 1px 0 #ffffff46,0 6px 21px #0005}\n#ap27 .device .audioWindow .avatar{width:63%;height:63%;border-radius:50%;box-shadow:0 0 0 1px #fffffa44}\n#ap27 .device .audioWindow .halo{position:absolute;width:72%;height:72%;border-radius:49% 51% 52% 48%;box-shadow:0 0 0 1px #ebae627a,0 0 0 3px #efa9541a,0 0 0 4px #ffbd7140,0 0 13px #d9925766}\n#ap27 .device .audioWindow .avatar svg{position:static}\n#ap27 .device .system{transition:background-color .24s}\n#ap27 .device .stream .camDot,#ap27 .device .tinyvideo>i{position:absolute;inset:10px auto auto 10px;width:9px;height:9px;padding:0;background:#56edab;border-radius:50%;box-shadow:0 0 0 2px #0e231dc9,0 1px 5px #0005;z-index:2}\n#ap27 .device .film .camDot{top:auto;bottom:calc(var(--low) + 56px);left:50%;visibility:hidden}\n#ap27 .device .deck .round[data-a=cam] i .camDot{display:block;padding:0;position:absolute;right:3%;top:3%;width:10px;height:10px;box-shadow:0 0 0 2px #1a2a27;background:#56edab;border-radius:100%}\n#ap27 .device .deck .round[data-a=cam] i{position:relative}\n#ap27 .device .tinyvideo>i:has(+*){display:none}\n#ap27 .device .tinyvideo:has(.camDot)>i{display:none}\n#ap27 .device .rail{background:radial-gradient(ellipse 104% 39% at 50% 0%,#30272b7a,transparent),#0b0b10}\n#ap27 .device[data-bar=active] .rail{background:radial-gradient(ellipse 105% 35% at 45% -5%,#16352fe0,transparent 90%),#0b0b10}\n#ap27 .device[data-bar=active] .system{background:linear-gradient(180deg,#134f40,#14674e)}\n#ap27 .device .rail .title{height:74px;padding:12px 0 13px;gap:12px}\n#ap27 .device .rail .title h1{font-size:clamp(25px,7.8cqw,35px);font-weight:690;letter-spacing:-1.15px;margin:0}\n#ap27 .device .rail .toptools,#ap27 .device .rail .title>[data-a=home]{display:flex;align-items:center;border-radius:26px;gap:0;background:linear-gradient(155deg,#ffffff13,#ffffff05 55%,#ffffff0d),#ffffff04;box-shadow:inset 0 1px 0 #ffffff34,inset 0 0 0 1px #ffffff0f,0 4px 12px #0001}\n#ap27 .device .rail .toptools{padding:0 2px}\n#ap27 .device .rail .title .ic{margin:0;width:44px;height:44px;color:#fffcfa}\n#ap27 .device .rail .title .toptools .ic{box-shadow:none;background:none}\n#ap27 .device .rail .title .ic svg{color:inherit;stroke-width:1.9}\n#ap27 .device .pins{padding:0 0 11px}\n#ap27 .device .favhead{display:none}\n#ap27 .device .favrow{gap:9px;padding:3px 0;margin:0;align-items:stretch}\n#ap27 .device .favrow .person{position:relative;width:calc((100% - 27px)/4);min-width:0;aspect-ratio: .845;overflow:hidden;border-radius:22px;isolation:isolate;justify-content:flex-end;align-items:flex-start;background:#25242b;gap:0;box-shadow:0 3px 9px #08080b22}\n#ap27 .device .favrow .person>.avatar{position:absolute;inset:0 auto auto 50%;transform:translateX(-50%);width:116%;height:auto;aspect-ratio:1;border-radius:0;box-shadow:none;z-index:-2}\n#ap27 .device .favrow .person>.avatar.photo{background-size:301% 301%}\n#ap27 .device .favrow .person:before{content:'';position:absolute;inset:0;background:linear-gradient(transparent 46%,#0a0a1020 53%,#090810bf 89%,#08070dc9);pointer-events:none;z-index:-1}\n#ap27 .device .favrow .person:after{content:'';position:absolute;inset:0;border-radius:inherit;box-shadow:inset 0 1px 0 #ffffff3d,inset 0 0 0 1px #ffffff18;pointer-events:none}\n#ap27 .device .favrow .person>span:last-child{padding:0 11px 10px;color:white;font-size:14px;letter-spacing:-.24px;font-weight:625;text-shadow:0 1px 4px #0008;width:100%;text-align:left}\n#ap27 .device .favrow .avatar i{display:none}\n#ap27 .device .favrow .person:has(.online)>span:last-child:before{content:'';display:inline-block;width:6px;height:6px;margin-right:5px;border-radius:50%;background:#71edb9;vertical-align:2px;box-shadow:0 1px 4px #0005}\n#ap27 .device .favrow .quickbadge{position:absolute;inset:7px auto auto 7px;border:0;background:#14121180;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);color:#ffe0a6;width:21px;height:21px;box-shadow:inset 0 1px 0 #ffffff38}\n#ap27 .device .favrow .quickbadge svg{width:13px;height:13px}\n#ap27 .device .segments{background:none;box-shadow:inset 0 -1px 0 #ffffff14;border-radius:0;padding:0;height:47px;gap:20px;align-items:center;backdrop-filter:none;-webkit-backdrop-filter:none}\n#ap27 .device .segments button{flex:none;padding:0 2px;font-size:16px;letter-spacing:-.33px;min-width:44px;min-height:44px;color:#97959f;font-weight:590;justify-content:center}\n#ap27 .device .segments .chosen{color:#fff;font-weight:675}\n#ap27 .device .segments [data-a=missed]{width:152px}\n#ap27 .device .segments i{height:2px;top:auto;bottom:0;left:1px;width:42px;border-radius:3px;background:#ffdea6;box-shadow:0 0 9px #ffcf7850}\n#ap27 .device .segments.right i{left:66px;width:148px}\n#ap27 .device .segments i:after{display:none}\n#ap27 .device .segments .nmiss:not(:empty){font-size:12px;font-weight:650;padding:2px 6px;background:#ff746622;color:#ff8c82;min-width:21px}\n#ap27 .device .feed{margin-top:0}\n#ap27 .device .feed h3{padding:17px 0 5px;color:#aaa9b4;font-size:13px;line-height:18px;font-weight:600;letter-spacing:.04px;text-transform:none}\n#ap27 .device .feed .journal{display:block;min-height:0;border-radius:0;transition:background .22s,border-radius .22s}\n#ap27 .device .journal .rowmain{display:flex;align-items:center}\n#ap27 .device .journal .personrow{margin-right:0!important;min-height:76px;gap:13px;position:relative}\n#ap27 .device .journal .avatar{width:48px;height:48px;box-shadow:inset 0 0 0 1px #fff1}\n#ap27 .device .journal .who{gap:4px}\n#ap27 .device .journal .who strong{font-size:17px;font-weight:605;letter-spacing:-.34px;color:#f8f6f7;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n#ap27 .device .journal .who small{font-size:13px;letter-spacing:-.11px;color:#a6a4af}\n#ap27 .device .journal .who span b{font-size:13px;font-weight:540;color:#aaa8b1}\n#ap27 .device .journal.miss .who small,#ap27 .device .journal.miss .who svg{color:#ff857c}\n#ap27 .device .journal .personrow time{font-weight:515;color:#a6a4ae;font-size:14px;letter-spacing:-.18px;padding:0;margin-left:auto}\n#ap27 .device .journal .callNow{color:#d6d4df;justify-content:flex-end;width:44px;padding-right:3px}\n#ap27 .device .journal .callNow svg{width:20px;height:20px;color:inherit}\n#ap27 .device .journal .callNow.unavailable{color:#8f8e98}\n#ap27 .device .journal .peekArrow{display:none}\n#ap27 .device .hasmini .journal .callNow{display:none}\n#ap27 .device .hasmini .journal .peekArrow{display:grid;place-items:center;width:17px;color:#aaa9b5;transition:transform .28s}\n#ap27 .device .journal .who span small{font-size:11px;color:var(--gold)}\n#ap27 .device .rail .dock{height:68px;border-radius:34px}\n#ap27 .device .dock .badge{display:none}\n#ap27 .device .stage:has(.audioWindow.br) .rail .dock,#ap27 .device .stage:has(.audioWindow.bl) .rail .dock{width:calc(100% - 2*var(--u) - 80px);transform:none;left:var(--u)}\n#ap27 .device .stage:has(.audioWindow.bl) .rail .dock{left:calc(var(--u) + 80px)}\n#ap27 .device .stage.hasmini .compact .tinyvideo.audioWindow{width:68px;height:68px;border-radius:50%}\n#ap27 .device .stage.hasmini .compact .tinyvideo.audioWindow.br,#ap27 .device .stage.hasmini .compact .tinyvideo.audioWindow.bl{bottom:calc(var(--pad) + 2px)}\n#ap27 .device.tablet .stage:has(.audioWindow) .rail .dock{width:min(86%,374px);left:50%;transform:translateX(-50%)}\n#ap27 .device.tablet .stage.hasmini .compact .tinyvideo.audioWindow.bl{bottom:104px}\n#ap27 .device .backcall{position:relative}\n#ap27 .device.narrow .rail .title{gap:8px;height:62px}\n#ap27 .device.narrow .rail .title h1{font-size:23px}\n#ap27 .device.narrow .rail .title .ic{width:40px}\n#ap27 .device.narrow .rail .title .toptools{padding:0}\n#ap27 .device.narrow .favrow .person>span:last-child{font-size:11px;padding:0 5px 8px}\n#ap27 .device.narrow .favrow .person{border-radius:16px}\n#ap27 .device.narrow .favrow .person:has(.online)>span:last-child:before{width:5px;height:5px;margin-right:3px}\n#ap27 .device.narrow .journal .personrow{gap:9px;min-height:65px}\n#ap27 .device.narrow .journal .avatar{width:40px;height:40px}\n#ap27 .device.narrow .journal .who strong{font-size:15px}\n#ap27 .device.narrow .journal .who small,#ap27 .device.narrow .journal .personrow time{font-size:12px}\n#ap27 .device.narrow .journal .callNow{width:44px}\n#ap27 .device.narrow .rail .dock button{font-size:11px}\n#ap27 .device.tablet .favrow .person{aspect-ratio:.96}\n#ap27 .device.tablet .rail .title h1{font-size:29px}\n#ap27 .device[data-bar=active] .stage{background:linear-gradient(180deg,#152822 0,#10201d 130px,#0b0b10 325px)}\n#ap27 .device[data-bar=active] .stage .rail{background:none}\n#ap27 .device .rail .journal.focusrow{border-radius:18px;box-shadow:0 0 0 6px #ffffff07;background:#ffffff07}\n#ap27 .device .journal .who>span>strong{line-height:1.28}\n#ap27 .device .journal .personrow time{font-weight:450;font-variant-numeric:tabular-nums}\n#ap27 .device .favrow .person:not(:has(.photo)) .initial{background:radial-gradient(circle at 30% 0%,#77624e,#333037);font-size:26px}\n#ap27 .device .favrow .person>.initial{height:100%;padding-bottom:18px}\n#ap27 .device .feed .row+.row:before{left:61px}\n#ap27 .device.narrow .feed .row+.row:before{left:49px}\n#ap27 .device.narrow .journal .personrow{gap:7px}\n#ap27 .device .rail .title .ic:active,#ap27 .device .favrow .person:active{scale:.93}\n#ap27 .device .rail .dock .lens,#ap27 .device .rail .dock{transition:width .3s cubic-bezier(.22,.8,.25,1)}\n#ap27 .device .stage:has(.audioWindow) .rail .dock .lens{transition:none}\n#ap27 .device .stage .compact .tinyvideo.audioWindow{background:radial-gradient(ellipse at 30% 10%,#4c4542,#17151b);box-shadow:inset 0 0 0 1px #ffffff35,inset 0 1px 0 #ffffff66,0 3px 14px #0005}\n#ap27 .device .stage .compact .audioWindow .avatar{width:70%;height:70%}\n#ap27 .device .stage .compact .audioWindow .halo{box-shadow:0 0 0 1.5px #f4cb86bd,0 0 0 4px #f1bd6e1f,0 0 8px #f1b15544}\n#ap27 .device .journal .who small{font-weight:465}\n\n\n\n#ap27 .device .full.ring .slider{height:clamp(64px,9cqh,78px);width:min(94%,364px);padding:6px;background:linear-gradient(140deg,#ffffff23,#ffffff09 63%,#ffffff16),#ffffff0d;isolation:isolate;--swipe:0}\n#ap27 .device .full.ring .slider:before{content:\"\";position:absolute;inset:0;border-radius:inherit;background:linear-gradient(90deg,transparent,#22cf784d);opacity:var(--swipe);transition:opacity .28s}\n#ap27 .device .full.ring .slider>div{inset:0 7% 0 23%;font-size:clamp(14px,4.1cqw,17px);font-weight:520;letter-spacing:-.31px;gap:4px;transition:opacity .25s}\n#ap27 .device .full.ring .slider.engaged>div,#ap27 .device .full.ring .slider.engaged:before{transition:none}\n#ap27 .device .full.ring .slider .grab{width:auto;height:100%;aspect-ratio:1}\n#ap27 .device .full.ring .slider.engaged .grab:before{display:none}\n#ap27 .device .full.ring .slider.engaged .grab svg{transform:rotate(calc(-18deg * var(--swipe)))}\n#ap27 .device .ring .slider>div span{color:#fff;opacity:.91}\n\n\n#ap27 .device:has(.full.ring):not(.tg) .system,#ap27 .device:has(.full.joining):not(.tg) .system,#ap27 .device:has(.full.live:not(.hasvideo)):not(.tg) .system{background:#101017}\n#ap27 .device .full.live:not(.hasvideo),#ap27 .device .full.joining,#ap27 .device .full.ring{background:radial-gradient(ellipse at 50% 46%,#44312577,transparent 58%),radial-gradient(110% 60% at 75% 64%,#2b213655,transparent 81%),linear-gradient(180deg,#101017,#16131b 45%,#0b0c13)}\n#ap27 .device .full.ring{color:#fffaf6;isolation:isolate;align-items:center;container-type:size}\n#ap27 .full.ring .posterName{padding:clamp(16px,5.7cqh,76px) 18px 0;position:relative;text-align:center;max-width:100%;flex:none}\n#ap27 .posterName .inviteType{display:flex;align-items:center;justify-content:center;gap:6px;color:#c2bfc9;font-size:clamp(14px,3.8cqw,17px);font-weight:500;letter-spacing:-.24px}\n#ap27 .posterName .inviteType b{font-weight:600;opacity:.72}\n#ap27 .inviteType svg,#ap27 .ring .i-Phone,#ap27 .ring .i-Video,#ap27 .ring .i-MessageCircle{fill:currentColor;stroke-width:1.55}\n#ap27 .full.ring .posterName h2{margin:clamp(6px,1.7cqh,15px) 0 5px;font-size:clamp(31px,min(6.6cqh,12cqw),58px);font-weight:670;letter-spacing:-.048em;line-height:1.14;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;padding:0 4px 3px;text-wrap:balance}\n#ap27 .full.ring .posterName h2.longName{font-size:clamp(24px,8cqw,40px)}\n#ap27 .full.ring .posterName p{font-size:clamp(15px,4.35cqw,18px);font-weight:460;letter-spacing:-.35px;color:#c5bec5}\n#ap27 .device .ring .portrait{flex:1;min-height:0;width:min(100%,560px);height:auto}\n#ap27 .device .full.ring .portrait .avatar{width:min(35cqw,40cqh,186px);animation:none;box-shadow:0 0 0 2px #1e1721,0 0 0 3px #ffe2af5c,0 0 33px #ffbd7623}\n#ap27 .device .portrait .avatar.initial{background:radial-gradient(ellipse at 30% -12%,#72554788,transparent 68%),linear-gradient(150deg,#2c2025,#211d28 86%);font-size:min(16cqw,18cqh,81px);font-weight:480;letter-spacing:-.035em;color:#ffe4bb;box-shadow:inset 0 1px 2px #ffe1b260,inset 0 -1px 0 #f6be7c31,0 0 22px #ffc27722}\n#ap27 .device .ring .portrait:before,#ap27 .device .joining .portrait:before,#ap27 .device .live .portrait:before{content:\"\";position:absolute;aspect-ratio:1;width:min(99cqw,99cqh,525px);background:radial-gradient(circle,#ffb75a00 13%,#ffb35b20 25%,#f2b77f0d 47%,transparent 68%);pointer-events:none}\n#ap27 .device .full.ring .bottomcall{padding:0 9px clamp(24px,6.1cqh,57px);gap:0;flex:none}\n#ap27 .device .full.ring .inways{padding:0;width:min(100%,425px);gap:clamp(16px,4.3cqh,40px)}\n#ap27 .device .full.ring .answers{--size:clamp(48px,6.7cqh,60px);display:grid;grid-template-columns:1fr 1fr;width:min(91%,355px);justify-items:center}\n#ap27 .device .full.ring .round{gap:9px;width:100%;font-size:clamp(13px,3.4cqw,14px);font-weight:500;letter-spacing:-.15px;color:#e3dee4}\n#ap27 .device .full.ring .round i{position:relative;width:var(--size);height:var(--size);background:linear-gradient(145deg,#ffffff19,#ffffff02 65%),#ffffff0d;box-shadow:inset 1px 1px 1px #fff3,inset -1px -1px 1px #ffffff18,0 5px 16px #0e0b1118;color:#faf7f7}\n#ap27 .device .full.ring .round.red i{background:linear-gradient(145deg,#fa756b,#fe504f 58%,#ef4047);color:#fff;box-shadow:inset 0 1px 1px #ffc7c6a8,0 3px 12px #fb36361c}\n#ap27 .device .full.ring .round i svg,#ap27 .device .full.ring .grab svg{height:45%;width:45%}\n#ap27 .device .full.ring .grab{background:linear-gradient(148deg,#4be18b,#2aca69 56%,#23be63);color:white;box-shadow:inset 0 1px 1px #ffffff87,inset 0 -1px 2px #15111a1a,0 3px 13px #18c07621}\n#ap27 .device .full.ring .slider>div{font-weight:500;color:#f7f6fb}\n#ap27 .device .layers .sheet.tones{width:min(100%,396px);padding:14px 14px 12px}\n#ap27 .device .sheet.tones .sheetTitle{margin:0 0 6px 6px}\n#ap27 .sheet.tones .sheetTitle h2{font-size:23px}\n#ap27 .toneRow{flex:none;display:flex;position:relative;gap:4px;padding-block:4px;align-items:center}\n#ap27 .toneRow+.toneRow:before{content:\"\";position:absolute;top:0;left:63px;right:9px;height:1px;background:#ffffff14}\n#ap27 .toneRow .listen{width:49px;height:49px}\n#ap27 .toneRow .listen i{display:grid;place-items:center;flex:none;width:36px;height:36px;border-radius:100%;background:#ffffff14;color:#f5f4f6;box-shadow:inset 0 1px 0 #ffffff17}\n#ap27 .toneRow.playing .listen i{background:var(--gold);color:#231f1c}\n#ap27 .listen .i-Play{margin-left:2px}\n#ap27 .listen svg{fill:currentColor;stroke-width:1.55}\n#ap27 .toneRow .pickTone{min-height:55px;gap:12px;width:auto;flex:1;justify-content:space-between;font-size:16px;letter-spacing:-.3px;font-weight:490;padding:0 7px}\n#ap27 .pickTone .soundForm{display:flex;align-items:center;justify-content:space-between;gap:2px;width:min(34%,93px);height:34px;margin-left:auto}\n#ap27 .soundForm i{flex:1;height:max(3px,var(--h));background:#aaa7b7;opacity:.62;border-radius:4px}\n#ap27 .pickTone svg{color:var(--gold);stroke-width:2.5}\n#ap27 .pickTone[aria-pressed=false] svg{visibility:hidden}\n#ap27 .pickTone[aria-pressed=true] span:first-child{color:var(--gold)}\n#ap27 .toneRow.playing .soundForm i{animation:apLevels .035s forwards;animation-delay:var(--at)}\n#ap27 .short .toneRow .pickTone{min-height:48px}\n\n\n#ap27 .device .layers.toneslayer{display:block;pointer-events:auto}\n#ap27 .device:has(.tonePage):not(.tg) .system{background:#101017}\n#ap27 .device .tonePage{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;background:linear-gradient(180deg,#101017,#0c0c12 65%);isolation:isolate;overflow:hidden;touch-action:pan-y}\n#ap27 .device .tonePage:before{content:\"\";position:absolute;inset:0;z-index:-1;background:radial-gradient(ellipse at 42% 31%,color-mix(in srgb,var(--accentTone) 14%,transparent),transparent 47%)}\n#ap27 .tHead{width:100%;display:flex;align-items:center;justify-content:center;height:clamp(54px,8cqh,73px);position:relative;flex:none}\n#ap27 .tHead button{position:absolute;left:var(--u)}\n#ap27 .tHead h2{font-size:18px;font-weight:625;letter-spacing:-.4px}\n#ap27 .device .tonePage .soundHero{position:relative;display:flex;flex-direction:column;align-items:center;flex:1;min-height:0;width:100%;touch-action:none}\n#ap27 .tonePage .landscape{width:100%;display:grid;place-items:center;position:relative;flex:1;min-height:0}\n#ap27 .device .ribbon{width:100%;height:100%;position:absolute;inset:0;pointer-events:none}\n#ap27 .device .mainListen{width:clamp(56px,9cqh,85px);aspect-ratio:1;border-radius:50%;box-shadow:inset 1px 1px 2px #ffffff66,inset -1px -1px 1px #ffffff32,0 6px 24px #100f1640;position:relative;background:linear-gradient(152deg,#ffffff33,#ffffff09 55%,#ffffff1d),#11111850;backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);color:white}\n#ap27 .mainListen svg{fill:currentColor}\n#ap27 .mainListen .i-Play{margin-left:4px}\n#ap27 .tonePage .titleSound{text-align:center;flex:none;display:flex;flex-direction:column;align-items:center;gap:14px;padding-block:0 clamp(20px,5.3cqh,52px)}\n#ap27 .tonePage .titleSound h2{font-size:clamp(21px,4cqh,34px);font-weight:620;letter-spacing:-.9px;line-height:1.13}\n#ap27 .tonePage .seeds{display:flex;gap:6px;align-items:center}\n#ap27 .tonePage .seeds i{background:#ffffff35;border-radius:50%;width:5px;height:5px;transition:scale .25s,background .25s}\n#ap27 .tonePage .seeds i.here{background:var(--accentTone);scale:1.3}\n#ap27 .tonePage .soundList{width:min(90%,490px);padding-bottom:clamp(23px,6.1cqh,54px);max-height:62%;overflow-y:auto;scrollbar-width:none;flex:none}\n#ap27 .tonePage .toneRow{height:clamp(49px,8.5cqh,73px);padding:0}\n#ap27 .tonePage .listen i{color:var(--color);background:color-mix(in srgb,var(--color) 12%,transparent);box-shadow:none;width:36px;height:36px}\n#ap27 .tonePage .toneRow.playing .listen i{background:var(--color);color:#16131c}\n#ap27 .tonePage .pickTone{min-height:44px;height:100%;font-size:clamp(16px,4.4cqw,18px)}\n#ap27 .tonePage .pickTone[aria-pressed=true] span:first-child{color:var(--light)}\n#ap27 .tonePage .pickTone svg{color:var(--color)}\n#ap27 .tonePage .soundForm i{background:var(--color)}\n#ap27 .tonePage .focused .soundForm i{opacity:1}\n#ap27 .device .full.joining .deck button:disabled{opacity:.55}\n\n#ap27 .callContext{padding:9px 16px 14px;font-weight:600;line-height:1.35;color:#cdc9d3;text-align:center;border-bottom:1px solid #fff2}\n#ap27 .chronoGlass .signal{height:12px;gap:1.6px}\n#ap27 .chronoGlass .signal i{width:2.4px}\n#ap27 .device .contactLine{display:flex;max-width:100%;align-items:center;justify-content:center;gap:.32em;min-width:0}\n#ap27 .device .contactLine span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.28;min-width:0}\n#ap27 .device .full.ring .posterName .contactLine{display:flex;letter-spacing:-.045em;margin-bottom:0}\n#ap27 .device .callingname .contactLine{font-size:clamp(28px,8cqw,38px);font-weight:640;letter-spacing:-.034em}\n#ap27 .device .callingname .contactLine.longName{font-size:clamp(21px,6.6cqw,31px)}\n#ap27 .device .callingname{width:92%;gap:3px;padding:0 0 8px;align-items:center}\n#ap27 .device.narrow .callnav{padding-inline:12px;gap:3px}\n#ap27 .device .full{--reveal:clamp(73px,12.2cqh,104px)}\n#ap27 .device .full .deck{background:transparent;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none;isolation:isolate}\n#ap27 .device .full .deck:after{display:none}\n#ap27 .device .deckGlass{position:absolute;inset:0;pointer-events:none;z-index:-1;background:radial-gradient(closest-side at 0% 40%,#ffffff1d,transparent 95%),linear-gradient(138deg,#ffffff18,#ffffff03 53%,#fff1),#4b485341;box-shadow:inset 0 1px 0 #ffffff17,inset 0 -3px 6px #ffffff10,0 6px 21px #0002;backdrop-filter:blur(19px) saturate(155%);-webkit-backdrop-filter:blur(19px) saturate(155%);border-radius:48px;transition:top .255s cubic-bezier(.36,0,.24,1),border-radius .23s}\n#ap27 .device .hasvideo .deckGlass{background:linear-gradient(135deg,#ffffff2b,#ffffff0b 51%,#ffffff1d),#110f14aa}\n#ap27 .device .deckGlass:after{content:'';position:absolute;inset:0;border-radius:inherit;padding:1px;pointer-events:none;background:linear-gradient(146deg,#ffffff95,#ffffff21 28%,transparent 42%,#ffffff21 68%,#ffffff6b 91%,#fff2);-webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);-webkit-mask-composite:xor;mask-composite:exclude}\n#ap27 .device .routing .deckGlass{top:calc(-1 * var(--reveal));border-radius:clamp(31px,9cqw,41px);transition-duration:.36s;transition-timing-function:cubic-bezier(.2,.82,.22,1.04)}\n#ap27 .device .routeRail{position:absolute;left:11px;right:11px;bottom:calc(100% - 1px);height:calc(var(--reveal) - 10px);display:grid;grid-template-columns:repeat(var(--routes),1fr);touch-action:none;isolation:isolate;transform-origin:64% 100%}\n#ap27 .device .routeRail:after{content:'';position:absolute;left:6%;right:6%;bottom:-5px;height:1px;background:linear-gradient(90deg,transparent,#ffffff20 16%,#ffffff20 84%,transparent)}\n#ap27 .device .routeRail .routeLens{position:absolute;pointer-events:none;left:0;top:0;width:calc(100% / var(--routes));height:100%;border-radius:clamp(22px,6.8cqw,31px);background:linear-gradient(148deg,#ffffff27,#ffffff03 58%,#ffffff15),#eeeef41e;box-shadow:inset 1px 1px 1px #ffffff54,inset 0 -1px 1px #ffffff45,inset 0 0 6px #fff1,0 2px 6px #0b081733}\n#ap27 .device .routeRail .outputKey{z-index:1;display:flex;flex-direction:column;justify-content:center;align-items:center;color:#fff;font-size:clamp(12px,3.3cqw,14px);font-weight:550;gap:clamp(4px,.75cqh,8px);line-height:1.24;letter-spacing:-.28px;border-radius:27px;touch-action:none;-webkit-touch-callout:none;user-select:none;-webkit-user-select:none;transition:color .115s,scale .14s}\n#ap27 .device .routeRail .outputKey.hot{color:#fff;font-weight:660}\n#ap27 .device .routeRail .outputKey:not(.hot){color:#c3c0cc}\n#ap27 .device .routeRail .outputKey span{display:block;max-width:97%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}\n#ap27 .device .routeRail .outputKey svg{width:clamp(24px,3.72cqh,34px);height:clamp(24px,3.72cqh,34px)}\n#ap27 .device .routeRail .outputKey:focus-visible{outline:2px solid #e4a54f;outline-offset:-1px}\n#ap27 .device .routeRail .outputKey:active{scale:.95}\n#ap27 .device .routeRail.leaving{pointer-events:none}\n#ap27 .device .deck .round[data-a=route] i>svg.i-Pods{width:47%;height:47%}\n#ap27 .device .full:not(.ring):not(.finished) .portrait,#ap27 .device .callingname,#ap27 .device .alerts,#ap27 .device .floatpip{transition:translate .34s cubic-bezier(.2,.82,.22,1)}\n#ap27 .device .full:has(.routing) .portrait,#ap27 .device .full:has(.routing) .callingname{translate:0 calc(var(--reveal) * -.5)}\n#ap27 .device .full:has(.routing) .alerts,#ap27 .device .full:has(.routing) .floatpip.bl,#ap27 .device .full:has(.routing) .floatpip.br{translate:0 calc(-1 * var(--reveal))}\n#ap27 .device .deck .round[data-a=route][aria-expanded=true] i{background:linear-gradient(135deg,#eeeef436,#eeedf122);color:#fff;box-shadow:inset 0 1px 1px #ffffff4d,inset 0 -1px 1px #fff3}\n\n#ap27 .device .avatar .staffMark{display:inline-flex;position:absolute;align-items:center;justify-content:center;left:85%;top:14%;translate:-50% -50%;flex:none;pointer-events:none;white-space:nowrap;letter-spacing:0;border-radius:100px;isolation:isolate;color:#f8e1ae;background:linear-gradient(144deg,#ffffff22,#ffffff04 55%,#ffffff0d),#211e24fa;box-shadow:inset 1px 1px 1px #fff4,inset -1px -1px .75px #fff1,0 0 0 2px #15131ae0,0 3px 8px #0005}\n#ap27 .device .avatar .staffMark.large{--mark:clamp(26px,min(9.2cqh,8.6cqw),37px);height:var(--mark);min-width:var(--mark);gap:calc(var(--mark)*.14);padding-inline:calc(var(--mark)*.22)}\n#ap27 .device .avatar .staffMark.large svg{width:calc(var(--mark)*.55);height:calc(var(--mark)*.55)}\n#ap27 .device .avatar .staffMark.role-op{color:#c6def8}\n#ap27 .device .avatar .staffMark.role-star{color:#ffda8b}\n#ap27 .device .avatar .staffMark.small{width:17px;height:17px;left:86%;top:10%;box-shadow:inset 0 1px 1px #fff3,0 0 0 1px #16141a}\n#ap27 .device .avatar .staffMark.small svg{width:11px;height:11px}\n\n\n\n@keyframes apPulse{50%{scale:1.04}}\n@keyframes apIn{0%{opacity:0;transform:scale(.6) translateY(9px)}70%{transform:scale(1.045)}100%{opacity:1;transform:scale(1)}}\n@keyframes apShine{to{background-position:-230% 0}}\n@keyframes apArrow{0%,100%{transform:translateX(-4px);opacity:.5}60%{transform:translateX(4px);opacity:1}}\n@keyframes apSlide{0%{transform:translateX(70%);opacity:.35}100%{opacity:1;transform:none}}\n@keyframes apSpin{to{transform:rotate(360deg)}}\n@media (prefers-reduced-motion:reduce){#ap27 *,#ap27 *:before,#ap27 *:after{animation:none!important;transition:none!important}}\n@media(max-width:580px){#ap27.solo .holder{border-radius:0}#ap27.solo{padding-top:env(safe-area-inset-top)}}\n@media(max-width:369px){#ap27 .labs button{font-size:11.5px;padding:0 4px;min-width:31px}}\n@container (height < 470px){\n #ap27 .surface:has(.portrait){flex-direction:row}\n #ap27 .portrait{width:37%;height:100%}\n #ap27 .callingname{width:57%;margin-bottom:5px}\n #ap27 .callingname h2{font-size:22px}\n #ap27 .callingname p{font-size:12px}\n #ap27 .pins{display:none}\n #ap27 .callnav{height:48px}\n #ap27 .portrait .avatar{width:min(50cqw,52cqh)}\n #ap27 .bottomcall .round{gap:4px}\n #ap27 .deck{--size:44px}\n #ap27 .inways{gap:6px}\n #ap27 .surface .floatpip{top:auto;bottom:0}\n #ap27 .alerts{bottom:100%;right:5px}\n #ap27 .deck .round>span{display:none}\n}\n@media(prefers-reduced-transparency:reduce){#ap27 .device .glass,#ap27 .device .deck,#ap27 .device .dock,#ap27 .sheet,#ap27 .keyglass,#ap27 .device .callnav .keys{background:#292831!important;backdrop-filter:none}}\n@media(max-width:355px){#ap27 .lab .roles button{padding-inline:3px}#ap27 .roles button:nth-child(3){min-width:64px}}\n\n@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){#ap27 .device .dock{background:#24232bef}}\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){#ap27 .device .dock{background:#21212b!important;backdrop-filter:none;-webkit-backdrop-filter:none}}\n\n@container (height < 505px){\n #ap27 .device .surface .floatpip.tr,#ap27 .device .surface .floatpip.tl{top:auto;bottom:2px;max-height:42%;height:42%}\n #ap27 .device .overlayVideo{top:3px}\n #ap27 .device .surface:has(.lightKey.holding) .floatpip.tr{translate:-57px 0}\n}\n@media (prefers-reduced-transparency:reduce){#ap27 .device .vt:not(:has(.holding)):before{background:#24232b;backdrop-filter:none}}\n@container (height < 670px){#ap27 .device .rail .favrow .person{aspect-ratio:1.03}#ap27 .device .rail .pins{padding-bottom:6px}#ap27 .device .rail .title{height:59px}#ap27 .device .rail .segments{height:43px}#ap27 .device .feed h3{padding-block:10px 4px}}\n@container (height < 530px){#ap27 .device .pins,#ap27 .device .priority{display:none}}\n\n\n@keyframes apLevels{to{background:#ffde9e;opacity:1}}\n@container (height < 630px){\n #ap27 .device .full.ring .posterName{padding-top:2.8cqh}\n #ap27 .device .full.ring .posterName h2{margin-top:5px;margin-bottom:0}\n #ap27 .device .full.ring .inways{gap:15px}\n #ap27 .device .full.ring .bottomcall{padding-bottom:22px}\n}\n@container (height < 470px){\n #ap27 .device .full.ring .inways{gap:9px}\n #ap27 .device .full.ring .bottomcall{padding-bottom:12px}\n #ap27 .device .full.ring .slider{height:55px}\n #ap27 .device .full.ring .round{gap:4px;--size:44px;font-size:12px}\n #ap27 .device .full.ring .posterName h2{font-size:24px;margin-top:1px}\n #ap27 .device .full.ring .posterName p{font-size:13px}\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){#ap27 .device .full.ring .slider,#ap27 .device .ring .answerText i{background:#292831!important;backdrop-filter:none}}\n\n\n@container (height < 490px){#ap27 .tonePage .titleSound{gap:4px;padding-bottom:5px}#ap27 .device .mainListen{width:44px}#ap27 .tonePage .seeds{display:none}#ap27 .tonePage .soundList{max-height:54%}}\n@media(prefers-reduced-transparency:reduce){#ap27 .device .mainListen{background:#2b2830;backdrop-filter:none}}\n\n\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){#ap27 .device .routeRail .routeLens{background:#f7f6f7}#ap27 .device .routeRail .outputKey.hot{color:#17151e}}\n@media(prefers-reduced-transparency:reduce),(prefers-contrast:more){#ap27 .device .full .deck{background:none!important}#ap27 .device .deckGlass{background:#292831!important;backdrop-filter:none}#ap27 .device .routeRail .outputKey:not(.hot){color:white}}\n@container (height < 520px){\n #ap27 .device .full{--reveal:64px}\n #ap27 .device .full:has(.routing) .portrait{scale:.82}\n #ap27 .device .routeRail .outputKey{font-size:11px;gap:3px}\n #ap27 .device .routeRail .outputKey svg{width:22px;height:22px}\n #ap27 .device .full:has(.routing) .alerts{right:auto}\n}\n\n\n\n/* Full-width contact page. Scrolling stops at the viewport, never at the source row. */\n#ap27 .rail.underContact{visibility:hidden;pointer-events:none}\n#ap27 .device .rail .journal .personrow{border-radius:16px;transition:opacity .13s}\n#ap27 .device .journal .personrow:active{scale:1;opacity:.68}\n#ap27 .device .priority{display:flex;align-items:center;padding:8px 13px 8px 10px;gap:4px;flex-shrink:0}\n#ap27 .device .priorityPeer{flex:1;min-width:0;justify-content:flex-start;gap:12px;text-align:left}\n#ap27 .device .priorityPeer>span:last-child{display:grid;gap:2px;flex:1}\n#ap27 .device .priorityPeer strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n#ap27 .device .priorityDial{border-radius:50%;color:#30220e;background:linear-gradient(150deg,#ffe4aa,#e0b56d)}\n#ap27 .device .hasmini .priorityDial{display:none}\n#ap27 .device .detail{--edge:clamp(16px,5.5cqw,26px);--head:clamp(58px,9cqh,72px);outline:0;isolation:isolate;overflow-x:hidden;overflow-y:auto;touch-action:pan-y pinch-zoom;overscroll-behavior-y:contain;overscroll-behavior-x:auto;background:#0e0e13;scroll-padding-top:var(--head)}\n#ap27 .device .personpage{display:block;position:relative;width:100%;height:auto;min-height:100%;margin:auto;padding:0 0 max(25px,var(--pad));color:#fcf9f7;--floor:#0e0e13}\n#ap27 .device .contactTop{display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:2;height:var(--head);margin-bottom:calc(-1 * var(--head));padding:0 var(--edge);pointer-events:none;background:linear-gradient(to bottom,#09090f57,transparent)}\n#ap27 .device .contactKey{height:44px;width:44px;border-radius:50%;pointer-events:auto;background:linear-gradient(147deg,#ffffff22,#ffffff05 63%,#ffffff0c),#11111870;color:#fff;box-shadow:inset 0 1px 1px #fff3,inset 0 0 0 .65px #fff3,0 3px 6px #0001;backdrop-filter:blur(16px) saturate(1.4);-webkit-backdrop-filter:blur(16px) saturate(1.4)}\n#ap27 .device .contactSave[aria-pressed=true]{color:#ffdc91}\n#ap27 .device .contactSave[aria-pressed=true] svg{fill:currentColor}\n#ap27 .contactBody{display:grid;grid-template-columns:minmax(0,1fr);gap:clamp(17px,3cqh,30px);width:100%;max-width:580px;margin:0 auto}\n#ap27 .contactHero{min-width:0}\n#ap27 .contactScene{isolation:isolate;position:relative;display:flex;align-items:flex-end;min-height:clamp(265px,min(103cqw,54cqh),520px);overflow:hidden;background:var(--floor)}\n#ap27 .contactPortrait{position:absolute;inset:0;z-index:-1;overflow:hidden;background:radial-gradient(ellipse at 18% 0%,var(--toneA),transparent 90%),radial-gradient(ellipse at 96% 28%,var(--toneB),transparent 87%),var(--floor)}\n#ap27 .contactPortrait:after{content:'';position:absolute;inset:0;pointer-events:none;background:linear-gradient(180deg,#0d0b1014,transparent 30%,#0a0a1012 51%,#0e0e13a8 77%,var(--floor) 100%)}\n#ap27 .device .contactPortrait>.avatar{width:100%;position:absolute;top:0;left:0;border-radius:0;height:100%;box-shadow:none;background-color:transparent}\n#ap27 .device .contactPortrait>.avatar.photo{height:auto;aspect-ratio:1;top:0}\n#ap27 .device .contactPortrait .avatar .staffMark.large{--mark:36px;right:var(--edge);left:auto;top:calc(var(--head)/2);translate:0 -50%;z-index:1;box-shadow:inset 0 1px 1px #ffffff38,inset 0 0 0 .7px #ffffff26,0 5px 16px #0002;background:linear-gradient(140deg,#ffffff1e,#ffffff07),#10101598;backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}\n#ap27 .personpage:has(.contactSave) .contactPortrait .avatar .staffMark.large{right:calc(var(--edge) + 52px)}\n#ap27 .device .monogram .contactPortrait>.avatar.initial{padding:0 0 10%;background:none;color:#fff2db;font-weight:510;font-size:clamp(72px,min(26cqw,14cqh),132px);text-shadow:0 2px 12px #100f1512}\n#ap27 .device .monogram .contactPortrait:before{content:'';position:absolute;inset:0;background:repeating-radial-gradient(circle at 50% 44%, #fff0 0 3px,#ffedd50d 3.5px 4px,#fff0 4.5px 8px);mask-image:radial-gradient(circle at 50% 44%,transparent 23%,black 42%,transparent 65%)}\n#ap27 .contactFocus{display:flex;align-items:center;justify-content:space-between;width:100%;gap:12px;padding:calc(var(--head) + 32px) var(--edge) 10px}\n#ap27 .contactWords{min-width:0;flex:1}\n#ap27 .device .contactHero h2{margin:0 0 4px;line-height:1.13;font-size:clamp(29px,9.3cqw,42px);font-weight:680;letter-spacing:-.04em;overflow-wrap:anywhere;text-wrap:balance;color:#fff}\n#ap27 .contactCaption{display:flex;align-items:center;flex-wrap:wrap;gap:2px 9px;font-size:15px;line-height:1.4;color:#e3dee3;letter-spacing:-.25px}\n#ap27 .contactCaption .presence{display:flex;align-items:center;gap:6px;white-space:nowrap}\n#ap27 .presence:before{content:'';display:block;width:6px;height:6px;background:#a5a2ac;border-radius:50%}\n#ap27 .presence.online:before{background:#75e3b2}\n#ap27 .presence.telegram:before{background:#7ccaff}\n#ap27 .contactButtons{display:flex;align-items:center;gap:10px;flex:none}\n#ap27 .device .contactScene .contactButtons button{width:clamp(48px,14cqw,62px);aspect-ratio:1;min-height:0;border-radius:50%;color:#fff;box-shadow:inset 0 1px 1px #ffffff60,inset 0 0 0 .65px #fff2,0 3px 12px #0001}\n#ap27 .contactButtons .contactPrimary{background:linear-gradient(153deg,#45df91,#16bc6c 74%,#26c478)}\n#ap27 .contactButtons .contactVideo{background:linear-gradient(135deg,#ffffff32,#ffffff0d),#ffffff14;backdrop-filter:blur(22px) saturate(150%);-webkit-backdrop-filter:blur(22px) saturate(150%)}\n#ap27 .contactButtons button svg{width:44%;height:44%}\n#ap27 .device .contactScene .contactButtons button:disabled{background:#37363e;color:#a6a4ae;box-shadow:none;cursor:default}\n#ap27 .contactPin{width:calc(100% - var(--edge)*2);min-height:48px;justify-content:flex-start;gap:10px;letter-spacing:-.31px;font-size:16px;text-align:left;padding:7px 0;margin:6px var(--edge) 0;color:#e9e9eb}\n#ap27 .contactPin:active{scale:1}\n#ap27 .contactPin svg{color:#f3d396}\n#ap27 .contactPin i{margin-left:auto;display:block;flex:none;border-radius:100px;padding:3px;width:47px;background:#484851;transition:background .19s}\n#ap27 .contactPin i:before{content:'';width:23px;height:23px;display:block;background:white;border-radius:50%;box-shadow:0 1px 3px #0003;transition:transform .23s cubic-bezier(.27,.96,.29,1.12)}\n#ap27 .contactPin[aria-checked=true] i{background:#2bbb7f}\n#ap27 .contactPin[aria-checked=true] i:before{transform:translateX(18px)}\n#ap27 .contactTimeline{padding-inline:var(--edge)}\n#ap27 .device .contactTimeline h3{margin:0 0 6px;padding:0;color:#f6f5f7;letter-spacing:-.035em;font-weight:630;font-size:20px;text-transform:none}\n#ap27 .callLog,#ap27 .logEmpty{margin:0;padding:0;list-style:none}\n#ap27 .callLog li{min-height:68px;display:flex;align-items:center;gap:13px;position:relative;padding:11px 0}\n#ap27 .callLog li+li:before{content:'';position:absolute;inset:0 0 auto 36px;height:.6px;background:#ffffff1a}\n#ap27 .callLog li>i{color:#c4c3cd;flex:none;display:grid;place-items:center;width:23px}\n#ap27 .callLog li>span{display:grid;gap:3px;flex:1}\n#ap27 .callLog b{font-size:16px;font-weight:550}\n#ap27 .callLog li.unanswered b,#ap27 .callLog li.unanswered i{color:#ff786e}\n#ap27 .callLog small{font-size:14px;color:#acaab6;letter-spacing:-.2px}\n#ap27 .callLog time{color:#b4b1bf;letter-spacing:-.3px;font-size:15px;font-variant-numeric:tabular-nums}\n#ap27 .logEmpty{font-size:15px;padding:14px 0;color:#b9b6c1}\n@container (height < 615px){\n #ap27 .contactPin{min-height:44px;margin-top:3px}\n #ap27 .callLog li{min-height:59px}\n}\n@container (width < 365px){\n #ap27 .contactCaption,#ap27 .callLog small{font-size:13px}\n #ap27 .contactPin,#ap27 .callLog b{font-size:15px}\n #ap27 .contactButtons{gap:7px}\n}\n@container (width >= 630px){\n #ap27 .device .personpage .contactBody{grid-template-columns:minmax(0,1fr) minmax(0,1fr);max-width:900px;align-items:start;gap:0;padding-top:0}\n #ap27 .device .personpage .contactTop{width:50%}\n #ap27 .contactTimeline{padding-top:var(--edge)}\n #ap27 .contactScene{min-height:clamp(230px,min(100cqh - 62px,48cqw),460px)}\n #ap27 .device .contactScene .contactButtons button{width:49px}\n #ap27 .device .contactHero h2{font-size:31px}\n #ap27 .contactCaption{font-size:14px}\n}\n@media (prefers-reduced-transparency:reduce){\n #ap27 .device .contactKey,#ap27 .contactButtons .contactVideo{background:#2b292e;backdrop-filter:none}\n}\n\n\n#ap27 .speedContact{position:relative;flex:0 0 calc((100% - 27px)/4);scroll-snap-align:start}\n#ap27 .device .favrow .speedContact>.person{width:100%;height:100%}\n#ap27 .speedDial{position:absolute;width:37px;height:37px;top:0;left:0;color:#ffe1a3}\n#ap27 .speedDial svg{fill:currentColor;padding:5px;width:23px;height:23px;border-radius:50%;background:#151112aa;box-shadow:inset 0 0 0 1px #ffffff38}\n#ap27 .hasmini .speedDial{display:none}\n#ap27 .speedDial:active{scale:.86}\n#ap27 .device .contactPortrait .avatar.photo{background-size:301% 301%}\n#ap27 .device .contactPin[aria-checked=true] svg{fill:currentColor}\n#ap27 .device .journal .who>span{min-width:0}\n#ap27 .device .journal .who small{flex-wrap:nowrap;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;display:block}\n#ap27 .device .journal .who small svg{display:inline-block;margin-right:5px;vertical-align:-2px}\n#ap27 .device .journal .who>span small{flex-shrink:0}\n@container (height < 515px){\n #ap27 .device .rail .title{height:51px;padding:3px 0}\n #ap27 .device .rail .pins{display:none}\n #ap27 .device .rail .priority{margin:2px 0 5px;padding-block:4px}\n #ap27 .device .rail .priority .avatar{width:41px;height:41px}\n #ap27 .device .rail .priorityPeer strong{font-size:17px}\n #ap27 .device .rail .segments{height:40px}\n #ap27 .device .rail .dock{height:59px;bottom:6px}\n}\n@container (height < 395px){\n #ap27 .device .rail:has(.searchon) .dock,#ap27 .device .rail:after,#ap27 .device .rail .priority,#ap27 .device .rail .perm{display:none}\n #ap27 .device .rail .feed{padding-bottom:80px;mask-image:none;-webkit-mask-image:none}\n #ap27 .device .rail .search.searchon{margin-bottom:3px}\n #ap27 .device .rail:has(.searchon) .feed{padding-bottom:32px}\n #ap27 .device .rail .title:has(~.searchon){display:none}\n #ap27 .device .rail .title~.searchon~.segments{display:none}\n}\n\n/* Dock the live preview inside the persistent call strip while reading a profile. */\n#ap27 .device .stage.hasmini:has(.detail) .compact .tinyvideo:is(.tl,.tr,.bl,.br,.audioWindow){\n inset:4px 12px auto auto; width:34px;height:34px;border-radius:12px;\n pointer-events:none;box-shadow:0 0 0 .75px #ffffff56;animation:none;\n}\n#ap27 .device .stage.hasmini:has(.detail) .compact .tinyvideo.audioWindow{border-radius:50%;background:#0002}\n#ap27 .device .stage.hasmini:has(.detail) .compact .tinyvideo.audioWindow .avatar{width:89%;height:89%;font-size:15px}\n#ap27 .device .stage.hasmini:has(.detail) .compact .tinyvideo:not(.audioWindow) svg{display:none}\n#ap27 .device .stage.hasmini:has(.detail) .compact .tinyvideo .camDot{top:3px;left:4px;width:6px;height:6px}\n#ap27 .device .stage.hasmini:has(.detail) .compact .backcall{padding-inline:49px}\n#ap27 .device .stage.hasmini:has(.detail) .compact .backcall span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}\n#ap27 .device .stage.hasmini:has(.detail) .compact .backcall time{flex:none}\n\n/* One contact, one optical axis across dialing, joining and the live call. */\n#ap27 .device .full:is(.live,.dial,.joining,.finished,.resultExit):not(.hasvideo){\n background:radial-gradient(ellipse at 45% 45%,#0a080532 0%,#0e0e16a8 62%,#090a12db 100%),radial-gradient(ellipse 75% 65% at 20% 27%,var(--toneA),transparent),radial-gradient(ellipse 76% 75% at 83% 63%,var(--toneB),transparent),#15131a\n}\n#ap27 .device .full:is(.live,.dial,.joining,.finished,.resultExit) .callnav{flex:none}\n#ap27 .device .full:not(.hasvideo) .callnav .keys{gap:4px;padding-inline:12px;box-shadow:none;background:none;backdrop-filter:none;-webkit-backdrop-filter:none}\n#ap27 .device .full:not(.hasvideo) .callnav .keys:after{display:none}\n#ap27 .device .full:not(.hasvideo) .callnav .keys .roller{width:24px;line-height:25px;font-size:19px}\n#ap27 .device .full:not(.hasvideo) .callnav .glass{width:44px;height:44px;background:linear-gradient(145deg,#fff1,transparent 58%,#ffffff0d),#ffffff0b;box-shadow:inset 0 1px 1px #ffffff24,inset 0 0 0 .6px #ffffff18}\n#ap27 .device .full:not(.hasvideo) .callnav .glass:before{opacity:.42}\n#ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .callingname{width:100%;max-width:92%;padding:0;gap:4px;flex:none}\n#ap27 .device .callingname .contactLine{letter-spacing:-.043em;font-size:clamp(31px,10.2cqw,48px);font-weight:620;line-height:1.13}\n#ap27 .device .callingname .contactLine.longName{font-size:clamp(21px,6.6cqw,32px)}\n#ap27 .device .callingname .chronoGlass{display:flex;align-items:center;justify-content:center;min-height:25px;max-width:100%}\n#ap27 .device .callingname .elapsed,#ap27 .device .callingname .calling{min-width:0;color:#e6e3e3d9;margin:0;font-size:18px;font-weight:510;gap:8px;letter-spacing:-.01em;line-height:1.35;font-variant-numeric:tabular-nums}\n#ap27 .device .callingname .signal{height:13px;gap:2px}\n#ap27 .peerSilence{display:inline-flex;color:#ffaea1;align-items:center}\n#ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .portrait{height:clamp(64px,69%,440px);width:min(100%,560px);flex-shrink:1;min-height:0}\n#ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .portrait>.avatar{width:min(46cqw,53cqh,212px);box-shadow:0 0 0 2px #332528,inset 0 0 0 .8px #fff3,0 0 0 3px #f7d9a85e,0 10px 24px #100f151f;animation:none}\n#ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .portrait .avatar.initial{font-size:min(18cqw,21cqh,82px);font-weight:520}\n#ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .portrait:before{background:radial-gradient(circle,#ffdb8d14 23%,#ffc26e18 34%,transparent 67%)}\n#ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .bottomcall{flex:none;padding-bottom:clamp(19px,5.4cqh,50px)}\n/* The first group houses ongoing controls. End stays in easy reach across all states. */\n#ap27 .device .full .deck{--size:clamp(55px,min(16.1cqw,10cqh),70px);--sep:clamp(10px,3.8cqw,19px);--rimGap:6px;gap:0;justify-content:space-between;width:min(94%,376px);padding:var(--rimGap) 0 var(--rimGap) var(--rimGap)}\n#ap27 .device .full .deck.n3{width:min(78%,285px)}\n#ap27 .device .full .deck.n2{width:min(58%,207px)}\n#ap27 .device .full .deckGlass{right:calc(var(--size) + 2 * var(--rimGap) + var(--sep));border-radius:100px;background:linear-gradient(147deg,#ffffff1e,#ffffff07 63%,#ffffff0e),#ffffff09;box-shadow:inset 0 1px 0 #ffffff17,inset 0 -3px 6px #ffffff08,0 6px 21px #0001;transition:top .31s cubic-bezier(.27,.75,.22,1),right .28s cubic-bezier(.22,.75,.26,1),border-radius .31s}\n#ap27 .device .full.hasvideo .deckGlass{background:linear-gradient(145deg,#ffffff29,#ffffff0d 60%,#ffffff21),#121118a8}\n#ap27 .device .full .deck:not(.routing) .deckGlass:after{opacity:.72}\n#ap27 .device .full .deck.routing .deckGlass{right:0;border-radius:clamp(29px,8cqw,39px);background-color:#2b272fdb}\n#ap27 .device .full .deck .round{height:var(--size);width:var(--size);flex:1}\n#ap27 .device .full .deck .round.red{margin-left:calc(var(--sep) + var(--rimGap));margin-right:0;flex:0 0 calc(var(--size) + 2 * var(--rimGap))}\n#ap27 .device .full .deck .round.red i{width:calc(var(--size) + 2 * var(--rimGap));height:calc(var(--size) + 2 * var(--rimGap));flex:none;background:linear-gradient(145deg,#ff6054,#fd3b39 54%,#ed3338);box-shadow:inset 0 1px 1px #ffffff73,inset 0 0 0 .8px #ffffff24,0 5px 16px #f8303117;transition:transform .28s cubic-bezier(.24,.84,.21,1)}\n#ap27 .device .full .deck .round.red i>svg:first-child{width:46%;height:46%}\n#ap27 .device .full .deck.routing .round.red i{transform:scale(.82)}\n#ap27 .device .full .deck .round:not(.red,.white,.active,.locked) i{box-shadow:none;background:none}\n#ap27 .device .full .deck .round:not(.red) i{position:relative;isolation:isolate}\n#ap27 .device .full .deck .round:not(.red) i>svg:first-child{width:46%;height:46%}\n#ap27 .device .full .deck .round.micControl{scale:1}\n#ap27 .device .full .deck .round.micControl i{overflow:hidden;background:none;box-shadow:none;color:#fcfcfc;transition:color .14s,transform .24s cubic-bezier(.19,.89,.28,1)}\n#ap27 .device .full .deck .round.micControl i:before{content:'';position:absolute;inset:0;z-index:-1;background:#fff;border-radius:50%;opacity:0;transform:scale(.65);transition:transform .24s cubic-bezier(.2,.8,.2,1.08),opacity .145s}\n#ap27 .device .full .deck .round.micControl[aria-pressed=true] i:before{opacity:1;transform:none}\n#ap27 .device .full .deck .round.micControl[aria-pressed=true] i{color:#17161b}\n#ap27 .device .full .deck .round.micControl i>svg{grid-area:1/1;width:46%;height:46%;transition:opacity .115s}\n#ap27 .micControl[aria-pressed=true] .i-Mic,#ap27 .micControl[aria-pressed=false] .i-MicOff{opacity:0}\n#ap27 .micControl .i-MicOff path:last-child{stroke-dasharray:27;stroke-dashoffset:27;transition:stroke-dashoffset .2s cubic-bezier(.3,.72,.24,1)}\n#ap27 .micControl[aria-pressed=true] .i-MicOff path:last-child{stroke-dashoffset:0}\n@container (height < 610px){\n #ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .callingname .contactLine{font-size:28px}\n #ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .callingname .elapsed,#ap27 .device .full .callingname .calling{font-size:16px}\n #ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .callingname{gap:0}\n #ap27 .device .full .deck{--size:clamp(47px,13.8cqw,58px);--rimGap:5px}\n #ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .bottomcall{padding-bottom:18px}\n}\n@container (height < 470px){\n #ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .callingname{width:48%}\n #ap27 .device .full:is(.live,.joining,.dial,.finished,.resultExit) .portrait{width:48%;height:97%}\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #ap27 .device .full .deckGlass{background:#2b2930!important}\n}\n\n#ap27 .device .full .deck .round.micControl:active{scale:1}\n#ap27 .device .full .deck .round.micControl:active i{transform:scale(.94)}\n#ap27 .device .full .deck .round.micControl i svg{max-width:31px;max-height:31px}\n#ap27 .device .full .deck .round.locked i{background:none;box-shadow:none;color:#b9b6c1}\n#ap27 .device .full .deck .round.locked:active{scale:1}\n#ap27 .device .full .deck .round.locked:active i{transform:none}\n#ap27 .videoPadlock{transform-box:fill-box;transform-origin:center}\n#ap27 .locked:active .videoPadlock{color:#ffda93}\n/* The name is centered independently of the district. The avatar only carries the role. */\n#ap27 .device .portrait .avatar .staffMark.large{\n --mark:clamp(23px,min(7.4cqw,10cqh),30px);\n width:var(--mark);height:var(--mark);padding:0;border-radius:50%;\n top:14.65%;left:85.35%;color:#fff3dc;\n background:linear-gradient(145deg,#ffffff33,#ffffff07 62%,#ffffff1a),#27211ece;backdrop-filter:blur(8px) saturate(115%);-webkit-backdrop-filter:blur(8px) saturate(115%);\n box-shadow:inset 0 1px .7px #ffffff57,inset 0 0 0 .7px #ffffff2a,0 1px 5px #150f194a\n}\n#ap27 .device .portrait .avatar .staffMark.large svg{width:58%;height:58%}\n#ap27 .device .portrait .avatar .staffMark.large.role-op{background-color:#1d2736dd;color:#dbedff}\n#ap27 .device .portrait .avatar .staffMark.large.role-star{background-color:#362612dd;color:#ffe0a2}\n#ap27 .device .full .districtText{display:inline-flex;align-items:center;font-size:inherit;color:inherit;font-weight:520;letter-spacing:-.02em;line-height:1.1;flex:none;font-variant-numeric:tabular-nums}\n#ap27 .device .full .districtText:before{content:'';width:3px;height:3px;border-radius:50%;background:currentColor;opacity:.62;margin:0 9px}\n#ap27 .device .callingname .districtText{font-size:16px;color:#e0d9cfd9}\n#ap27 .device .inviteType .districtText:before{margin-left:1px;margin-right:7px}\n@container (height < 610px){#ap27 .device .callingname .districtText{font-size:15px}}\n\n/* Signal quality belongs to the call clock. Keep the 44px touch area out of layout. */\n#ap27 .device .elapsed .signal i{transform-origin:50% 100%}\n#ap27 .device .elapsed .weakControl{display:inline-flex;position:relative;align-items:center;gap:7px;line-height:1.2;font-size:clamp(13px,3.8cqw,16px);font-weight:550;letter-spacing:-.012em;white-space:nowrap;color:#ffcb83;background:none;box-shadow:none;padding:0;border:0}\n#ap27 .device .elapsed .weakControl:before{content:\"\";position:absolute;inset:50% -4px auto;height:44px;transform:translateY(-50%)}\n#ap27 .device .elapsed .weakControl:after{content:\"\";width:3px;height:3px;background:#fff5;border-radius:50%;margin-left:2px}\n#ap27 .device .elapsed .weakControl .signal.weak{color:inherit}\n#ap27 .device .elapsed .signal.weak i:not(:first-child){background:currentColor;opacity:.29}\n\n/* The video chip has exactly the same geometry at every signal level. */\n#ap27 .device .overlayVideo .videoname{\n position:relative;gap:7px;padding:7px 13px 7px 7px;\n background:linear-gradient(145deg,#fff3,transparent 54%,#fff1),#52505aeb;\n color:#fff;text-shadow:0 1px 3px #15111a52;\n box-shadow:inset 0 1px 0 #ffffff6b,inset 0 -1px 0 #ffffff28,inset 1px 0 1px #ffffff38,inset -1px 0 1px #ffffff1a,0 2px 8px #0000000d\n}\n/* Lift shadows and tame highlights in the existing glass layer, without sampling video frames. */\n@supports ((-webkit-backdrop-filter:blur(1px)) or (backdrop-filter:blur(1px))){\n #ap27 .device .overlayVideo .videoname{\n  background:linear-gradient(147deg,#ffffff38 1%,#ffffff09 41%,transparent 66%,#ffffff19),#211b2914;\n  -webkit-backdrop-filter:blur(14px) saturate(175%) brightness(.55) contrast(.46);\n  backdrop-filter:blur(14px) saturate(175%) brightness(.55) contrast(.46)\n }\n}\n#ap27 .device .overlayVideo .videoname>.avatar{width:36px;height:36px;flex:none}\n#ap27 .device .overlayVideo .videoname>span:last-child{min-width:0}\n#ap27 .device .overlayVideo .videoname b{line-height:18px;font-size:15px;letter-spacing:-.02em;font-weight:625}\n#ap27 .device .videoname .elapsed{color:#fff;margin-top:1px;font-size:12px;line-height:15px;gap:5px;font-weight:560;letter-spacing:0;font-variant-numeric:tabular-nums}\n#ap27 .device .videoname .elapsed .signal{height:11px;gap:1.75px;flex:none}\n#ap27 .device .videoname .elapsed .signal i{width:2.5px}\n#ap27 .device .videoname .elapsed .signal i:first-child{height:33%}\n#ap27 .device .videoname .elapsed .weakControl{position:static;color:#ffcc78;line-height:0;border-radius:0;transform:none;scale:none}\n#ap27 .device .videoname .elapsed .weakControl:before{inset:0;height:auto;transform:none;border-radius:30px}\n#ap27 .device .videoname .elapsed .weakControl:after{display:none}\n#ap27 .device .videoname .elapsed .weakControl:active .signal{opacity:.7}\n\n/* Keep the key and both lines on one optical axis, even across a landscape tablet. */\n#ap27 .device .layers .sheet.keys{\n width:min(100%,272px);padding:0;gap:clamp(10px,1.55cqh,13px)\n}\n#ap27 .device .sheet.keys .keydetail{\n width:min(100%,clamp(216px,64cqw,248px))\n}\n#ap27 .device .sheet.keys .keydetail span{\n font-size:clamp(36px,11.3cqw,46px);width:1.2em;height:1.2em\n}\n#ap27 .device .sheet.keys .keyCaption{\n display:flex;align-items:center;justify-content:center;gap:5px;line-height:1.27;\n font-size:clamp(15px,4.35cqw,17px);font-weight:600;letter-spacing:-.4px;\n color:#f9f5ee;white-space:nowrap;pointer-events:none\n}\n#ap27 .device .sheet.keys .keyCaption svg{width:1em;height:1em;color:#eed09c;margin:0}\n#ap27 .device .sheet.keys p.keyCopy{\n color:#d5cfd5;font-size:clamp(13px,3.55cqw,14px);line-height:1.35;\n letter-spacing:-.15px;font-weight:450;text-wrap:balance\n}\n\n/* The same contact geometry as the connected call. Reserve the exact former deck height. */\n#ap27 .device :is(.finished,.resultExit) .callnav{pointer-events:none}\n#ap27 .device :is(.finished,.resultExit) .brand{opacity:.68}\n#ap27 .device :is(.finished,.resultExit) .chronoGlass{position:relative}\n#ap27 .device :is(.finished,.resultExit) .endStatus{display:flex;align-items:center;justify-content:center;gap:7px;line-height:1.35;letter-spacing:-.02em;color:#e6e3e3ed;font-size:clamp(15px,4.4cqw,18px);font-weight:490;white-space:nowrap}\n#ap27 .device :is(.finished,.resultExit) .endStatus svg{color:#eccfa7}\n#ap27 .device :is(.finished,.resultExit) .endStatus.issue svg{color:#ff9790}\n#ap27 .device :is(.finished,.resultExit) .endStatus time{display:inline-flex;align-items:center;gap:7px;color:#fffbf6;font-weight:570;letter-spacing:-.01em}\n#ap27 .device :is(.finished,.resultExit) .endStatus time:before{content:'';width:3px;height:3px;background:currentColor;opacity:.5;border-radius:50%}\n#ap27 .device :is(.finished,.resultExit) .endReply{position:absolute;display:flex;align-items:center;justify-content:center;gap:5px;width:max-content;top:calc(100% + 4px);color:#e6d5bd;white-space:nowrap;font-size:14px}\n#ap27 .device :is(.finished,.resultExit) .outcome{gap:0;justify-content:center}\n#ap27 .device :is(.finished,.resultExit) .portrait .avatar{margin:0;height:auto}\n#ap27 .device :is(.finished,.resultExit) .portrait:before{content:'';position:absolute;aspect-ratio:1;width:min(99cqw,99cqh,525px)}\n#ap27 .device :is(.finished,.resultExit) .endactions{--action-height:calc(clamp(55px,min(16.1cqw,10cqh),70px) + 12px);height:calc(var(--action-height) + 11px);margin-bottom:-11px;display:flex;align-items:flex-end;justify-content:center;width:100%;flex-direction:row;gap:clamp(18px,9cqw,52px);padding:0}\n#ap27 .device .endactions .afterKey{height:calc(var(--action-height) + 10px);width:clamp(104px,30cqw,126px);display:flex;flex-direction:column;justify-content:flex-end;gap:9px;color:#fffaf6;font-size:clamp(13px,3.55cqw,15px);font-weight:550;letter-spacing:-.02em;line-height:18px;white-space:nowrap;touch-action:manipulation}\n#ap27 .device .endactions .afterKey i{position:relative;width:calc(var(--action-height) - 17px);min-width:44px;aspect-ratio:1;border-radius:50%;display:grid;place-items:center;box-shadow:inset 0 1px 1px #ffffff66,inset 0 -1px 2px #ffffff10,0 3px 14px #0001;flex:none;color:white}\n#ap27 .device .endactions .afterKey i>svg:first-child{width:46%;height:46%}\n#ap27 .device .endactions .retry i{background:linear-gradient(155deg,#45dc96,#20bc73 65%,#1ab272)}\n#ap27 .device .endactions .done i{background:linear-gradient(144deg,#ffffff33,#ffffff11 65%,#ffffff22),#ffffff0d;box-shadow:inset 0 1px 1px #ffffff54,inset 0 0 0 .7px #ffffff2a,0 2px 6px #0001}\n#ap27 .device .endactions .done i>svg:first-child{stroke-width:2.25;width:49%;height:49%}\n#ap27 .device .returnArc{position:absolute;inset:0;width:100%;height:100%;max-width:none;max-height:none;display:block;color:#fff7e6c4;stroke-dasharray:100;pointer-events:none}\n@container (height < 610px){\n #ap27 .device :is(.finished,.resultExit) .endactions{--action-height:calc(clamp(47px,13.8cqw,58px) + 10px)}\n #ap27 .device :is(.finished,.resultExit) .endactions .afterKey{gap:5px}\n}\n@container (height < 470px){\n #ap27 .device :is(.finished,.resultExit) .endStatus{font-size:14px;gap:4px;flex-wrap:wrap;white-space:normal}\n #ap27 .device :is(.finished,.resultExit) .endReply{font-size:12px}\n}\n@media (prefers-reduced-motion:reduce){#ap27 .device .returnArc{display:none}}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){#ap27 .device .endactions .done i{background:#393840}}\n\n#ap27 .device .stillArt{width:100%;height:100%;position:absolute;inset:0;pointer-events:none}\n#ap27 .device .finished .videoFade{position:absolute;inset:0;pointer-events:none;background:#111119;opacity:0}\n\n\n/* Operator workspace. Each column has its own responsive coordinates. */\n#ap27 .device.tablet .stage>.resultExit{container-type:size}\n#ap27 .device.tablet .stage{--call-list:clamp(318px,34%,452px)}\n#ap27 .device.tablet .rail{width:var(--call-list);--u:clamp(14px,1.55cqw,22px);container-type:inline-size}\n#ap27 .device.tablet .rail .title{gap:7px}\n#ap27 .device.tablet .rail .title h1{font-size:clamp(22px,6.6cqw,29px);letter-spacing:-.043em}\n#ap27 .device.tablet .rail .toptools>.ic{width:43px}\n#ap27 .device.tablet .session,#ap27 .device.tablet .detail{left:var(--call-list);container-type:size}\n#ap27 .device.tablet .session:has(.hasvideo),#ap27 .device.tablet .stage:has(.launch) .session{left:0}\n#ap27 .device.tablet .detail .personpage{max-width:100%}\n#ap27 .device.tablet .callnav{height:clamp(65px,9cqh,94px);padding-inline:clamp(16px,3.8cqw,36px)}\n#ap27 .device.tablet .full{--u:clamp(16px,3.8cqw,36px)}\n#ap27 .device.tablet .full .deck{width:min(94%,408px)}\n#ap27 .device.tablet .full .deck.n3{width:min(78%,298px)}\n#ap27 .device.tablet .full .deck.n2{width:min(58%,222px)}\n#ap27 .device.tablet .stage:has(.session:not([hidden])) .rail .focusrow{background:#ffffff0b}\n#ap27 .device.tablet .stage:has(.session:not([hidden])) .rail .feed .callNow{visibility:hidden}\n#ap27 .device.tablet .stage:has(.session:not([hidden])) .detail{visibility:hidden}\n#ap27 .device.tablet .session .floatpip{width:clamp(130px,19cqw,212px)}\n#ap27 .device.tablet .session .hasvideo .stream .photo{transform:scale(1.002)}\n#ap27 .device.tablet .session .floatpip:is(.tl,.tr){top:76px}\n#ap27 .device.tablet .session .full.hasvideo .callnav{height:72px}\n#ap27 .device.tablet .rail .dock{width:calc(100% - 2*var(--u));max-width:378px}\n#ap27 .device.tablet .stage.hasmini .compact .tinyvideo.bl{bottom:104px}\n#ap27 .device.tablet .rail .pins .favrow .person{flex:1}\n#ap27 .device.tablet .rail .pins .favrow{gap:9px}\n#ap27 .device.tablet .rail .title:has(+.searchon){display:none}\n#ap27 .device.tablet .session .full .inways{width:min(90%,444px)}\n#ap27 .device.tablet .session .full.ring .posterName{padding-top:clamp(15px,5cqh,70px)}\n#ap27 .device.tablet .session .full .bottomcall .slider{max-width:380px}\n@container (orientation:landscape){\n #ap27 .device.tablet .session .floatpip{aspect-ratio:4/3;width:clamp(144px,17cqw,244px);max-height:34cqh}\n #ap27 .device.tablet .compact .tinyvideo:not(.audioWindow){aspect-ratio:4/3}\n}\n@container (width < 370px){\n #ap27 .device.tablet .rail .title .toptools .ic{width:40px}\n #ap27 .device.tablet .rail .title h1{font-size:22px}\n #ap27 .device.tablet .rail .title{gap:5px}\n #ap27 .device.tablet .rail .title .toptools{padding:0}\n}\n@container (height < 630px){\n #ap27 .device.tablet .session .full.ring .posterName{padding-top:12px}\n #ap27 .device.tablet .session .full.ring .posterName h2{font-size:32px}\n #ap27 .device.tablet .session .floatpip{max-height:30cqh}\n}\n@container (width > 630px){\n #ap27 .device.tablet .session .full:not(.ring) .portrait{height:clamp(140px,70%,520px)}\n #ap27 .device.tablet .session .full:not(.ring) .portrait>.avatar{width:min(45cqw,53cqh,238px)}\n}\n@container (height > 975px){\n #ap27 .device.tablet .session .full .bottomcall{padding-bottom:clamp(50px,9cqh,140px)}\n #ap27 .device.tablet .session .full:not(.ring) .portrait{height:min(56%,520px)}\n}\n\n\n\n/* The camera divides into two decisions without moving the portrait or the end-call control. */\n#ap27 .device .deck.asking{--ask-rise:clamp(28px,4.2cqh,35px)}\n#ap27 .device .full .deck.asking:not(.routing) .deckGlass{top:calc(-1 * var(--ask-rise));border-radius:clamp(30px,8.5cqw,42px)}\n#ap27 .cameraChoice{display:flex;align-items:center;justify-content:center;flex:2;min-width:88px;height:var(--size)}\n#ap27 .cameraChoice button{height:100%;flex:1;min-width:44px;isolation:isolate;border-radius:100px;position:relative}\n#ap27 .cameraChoice i{width:min(92%,calc(var(--size) - 7px));aspect-ratio:1;display:grid;place-items:center;border-radius:50%;box-shadow:inset 0 1px 1px #fff4,inset 0 0 0 .6px #ffffff18}\n#ap27 .cameraChoice .cameraNo i{color:#fbf9ff;background:linear-gradient(145deg,#ffffff22,#ffffff10)}\n#ap27 .cameraChoice .cameraYes i{color:#fff;background:linear-gradient(150deg,#41db91,#16b56e);box-shadow:inset 0 1px 1px #ffffff70,0 2px 12px #17b36e29}\n#ap27 .cameraChoice svg{width:49%;height:49%;stroke-width:2}\n#ap27 .cameraQuestion{position:absolute;inset:auto calc(var(--size) + 2 * var(--rimGap) + var(--sep)) calc(100% - 6px) 0;height:var(--ask-rise);text-align:center;display:flex;align-items:center;justify-content:center;letter-spacing:-.3px;font-size:clamp(14px,4.05cqw,17px);font-weight:550;white-space:nowrap;line-height:1.2;color:#fffaf6;pointer-events:none}\n#ap27 .device .deck.asking.routing .cameraChoice{visibility:hidden;flex:1;min-width:0}\n\n\n\n/* The first row never changes height. The glass behind Message opens in place. */\n#ap27 .device .full.ring .inways{\n position:relative;display:grid;grid-template-columns:100%;grid-template-rows:auto auto;justify-items:center;\n --action-d:clamp(48px,6.7cqh,60px);--caption-gap:9px;\n --offset:min(22.75%,88.75px);\n --tray-start:calc(50% - var(--offset) + var(--action-d) / 2 + clamp(9px,3.8cqw,17px));\n --tray-end:max(3%,50% - 182px)\n}\n#ap27 .device .full.ring .inways .answers{--size:var(--action-d)}\n#ap27 .device .full.ring .inways .answerText i{background:none;box-shadow:none}\n#ap27 .full.ring .replyGlass{\n display:block;position:absolute;pointer-events:none;top:0;height:var(--action-d);border-radius:100px;\n left:calc(50% + var(--offset) - var(--action-d) / 2);right:calc(50% - var(--offset) - var(--action-d) / 2);\n background:linear-gradient(145deg,#ffffff19,#ffffff02 65%),#ffffff0d;\n box-shadow:inset 1px 1px 1px #fff3,inset -1px -1px 1px #ffffff18,0 5px 16px #0e0b1118;\n transition:left .22s cubic-bezier(.44,0,.2,1),right .22s cubic-bezier(.44,0,.2,1),box-shadow .22s\n}\n#ap27 .full.ring .choosingReply .replyGlass{\n left:var(--tray-start);right:var(--tray-end);\n box-shadow:inset 0 1px 1px #ffffff40,inset 0 0 0 .6px #ffffff23,0 4px 12px #0001;\n transition:left .31s cubic-bezier(.2,.8,.2,1),right .28s cubic-bezier(.2,.8,.2,1),box-shadow .25s\n}\n#ap27 .full.ring .inways .answerText{transition:opacity .13s .09s,scale .15s}\n#ap27 .full.ring .choosingReply .answerText{opacity:0;pointer-events:none;transition:opacity .09s}\n/* Keep the red hit target identical throughout the morph, clear of the first phrase. */\n#ap27 .device .full.ring .inways .round.red{width:max-content;min-width:var(--action-d)}\n#ap27 .full.ring :is(.inlineReplies,.closingReplies){\n position:absolute;top:0;left:var(--tray-start);right:var(--tray-end);height:var(--action-d);\n display:flex;align-items:stretch;justify-content:center;z-index:1;gap:0;letter-spacing:-.3px\n}\n#ap27 .full.ring :is(.inlineReplies,.closingReplies)::after{\n content:\"С ответом\";position:absolute;top:calc(100% + var(--caption-gap));left:0;right:0;\n text-align:center;font-size:clamp(13px,3.4cqw,14px);line-height:1.2;font-weight:500;\n letter-spacing:-.15px;color:#e3dee4;pointer-events:none\n}\n#ap27 .full.ring .replyPhrase{\n display:flex;position:relative;justify-content:center;align-items:center;min-width:44px;\n flex:1 1 0;height:100%;border:0;background:none;box-shadow:none;padding:0 6px;\n font-size:clamp(13px,4cqw,16px);font-weight:500;line-height:1.13;\n color:#f9f6f7;transition:background-color .12s,opacity .12s\n}\n#ap27 .full.ring .replyPhrase:first-child{flex-grow:1.34;border-radius:80px 0 0 80px}\n#ap27 .full.ring .replyPhrase:last-child{border-radius:0 80px 80px 0}\n#ap27 .full.ring :is(.inlineReplies,.closingReplies)[data-count=\"3\"]{\n display:grid;grid-template-columns:42.5fr minmax(44px,27fr) 30.5fr;container-type:inline-size\n}\n#ap27 .full.ring [data-count=\"3\"] .replyPhrase{font-size:clamp(11px,6.65cqi,14px);padding:0 2px}\n#ap27 .full.ring [data-count=\"3\"] .replyPhrase:first-child{padding-left:6px}\n#ap27 .full.ring [data-count=\"3\"] .replyPhrase:last-child{padding-right:6px}\n#ap27 .full.ring .replyPhrase span{text-align:center;text-wrap:balance}\n#ap27 .full.ring .replyPhrase+.replyPhrase:before{content:'';position:absolute;inset:23% auto 23% 0;width:1px;transform:scaleX(.65);background:#ffffff42}\n#ap27 .full.ring .replyPhrase:active{scale:1;background-color:#ffffff12}\n#ap27 .full.ring .closingReplies{pointer-events:none}\n@container (width < 355px){\n #ap27 .device .full.ring .inways:has([data-count=\"3\"]){--tray-end:0px;--tray-start:calc(50% - var(--offset) + var(--action-d) / 2 + 8px)}\n}\n@container (height < 470px){\n #ap27 .device .full.ring .inways{--action-d:44px;--caption-gap:4px}\n #ap27 .full.ring :is(.inlineReplies,.closingReplies)::after{font-size:12px}\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #ap27 .cameraChoice .cameraNo i,#ap27 .full.ring .replyGlass{background:#343239}\n}\n\n\n/* Proposed treatment, isolated from the accepted reference. Enable with ?glass=unified.\n   Keep the single blur already used by each surface. No per-frame video sampling. */\n#ap27 .device{\n --call-glass:linear-gradient(147deg,#ffffff38 1%,#ffffff09 41%,transparent 66%,#ffffff19),#211b2914;\n --call-rim:inset 0 1px 0 #ffffff6b,inset 0 -1px 0 #ffffff28,inset 1px 0 1px #ffffff38,inset -1px 0 1px #ffffff1a,0 2px 8px #0000000d;\n --call-filter:blur(14px) saturate(175%) brightness(.55) contrast(.46)\n}\n#ap27 .device :is(\n .overlayVideo .videoname,.full.hasvideo .callnav .keys,.full .callnav .glass,\n .full .deck:not(.routing) .deckGlass,.full.ring .slider,.personpage .contactKey,\n .contactButtons .contactVideo,.rail .dock,.rail .glass),\n#ap27 .device .overlayVideo .vt:before{\n background:var(--call-glass);\n box-shadow:var(--call-rim);\n -webkit-backdrop-filter:var(--call-filter);\n backdrop-filter:var(--call-filter)\n}\n/* Leave the plain emoji strip, active states and the expanding route selector intact. */\n#ap27 .device .full:not(.hasvideo) .callnav .keys{\n background:none;box-shadow:none;-webkit-backdrop-filter:none;backdrop-filter:none\n}\n#ap27 .device .full .deck.routing .deckGlass{\n background:linear-gradient(151deg,#ffffff1a,transparent 58%),#34313bdd;\n box-shadow:var(--call-rim)\n}\n#ap27 .device .rail .dock{\n --call-filter:blur(10px) saturate(155%) brightness(.62) contrast(.55)\n}\n@media (prefers-reduced-transparency:reduce),(prefers-contrast:more){\n #ap27 .device{\n  --call-glass:#393840;--call-filter:none\n }\n #ap27 .device .rail .dock{--call-filter:none}\n #ap27 .device .full .deck.routing .deckGlass{\n  background:#2b2930;-webkit-backdrop-filter:none;backdrop-filter:none\n }\n}\n@supports not ((-webkit-backdrop-filter:blur(1px)) or (backdrop-filter:blur(1px))){\n #ap27 .device{--call-glass:#393840}\n}\n\n/* AMBAR · звонки: обвязка вида пакета под мини-приложение. Идёт последней, после стилей пакета.\n   Здесь только то, чего у стенда нет: место на странице приложения, отступы телеграма,\n   режим «телефон закрыт» и настоящие кадры камеры. Вёрстку экранов эти правила не трогают. */\n\n/* Корень живёт в теневом дереве: стили страницы сюда не заходят, наши — не выходят.\n   Слой страница может поднять или опустить сама: #ambarCalls[data-mode=…]{z-index:…}. */\n:host{all:initial;position:fixed;inset:0;display:block;pointer-events:none;z-index:200;\n --ct:var(--safe-top,0px);--cb:var(--safe-bottom,0px);--bar:0px}\n#ap27{position:absolute;inset:0;margin:0;pointer-events:none;-webkit-user-select:none;user-select:none;\n -webkit-text-size-adjust:100%;text-size-adjust:100%;-webkit-touch-callout:none}\n#ap27 input{-webkit-user-select:text;user-select:text}\n#ap27 .vpark{display:none}\n#ap27 .ctprobe{position:absolute;left:0;top:0;width:1px;height:var(--ct);visibility:hidden;pointer-events:none}\n\n/* Доступная область. Сверху — полоса высотой в отступ телеграма (её считает сама страница:\n   --safe-top); ниже — сцена пакета. Снизу сцена идёт до края экрана, как в рамке эталона,\n   а отступ нижней панели берётся от домашней полосы: 16 при ней, 11 без неё. */\n#ap27 .device{flex:1 1 auto;height:auto;min-height:0;align-self:stretch;--strip:var(--ct)}\n#ap27 .device.hosted{--pad:max(11px,calc(var(--cb) - 18px))}\n#ap27 .device.hosted .system{display:block;flex:none;height:var(--strip);padding:0;\n transition:height .3s cubic-bezier(.2,.8,.2,1),background-color .24s}\n/* Свёрнутый звонок: строка с именем (44) встаёт ровно в ряд кнопок телеграма (он же 44) —\n   между «закрыть» и «ещё», где прежняя страница держала состояние звонка. */\n#ap27 .device.hosted:has(.hasmini){--strip:max(0px,calc(var(--ct) - 44px))}\n#ap27 .device.hosted:has(.hasmini) .system{pointer-events:auto;cursor:pointer}\n/* Цвет полосы над экраном вызова — те же правила, что у строки состояния в рамке эталона. */\n#ap27 .device.hosted.incall .system{background:linear-gradient(180deg,#1e191d,#281f21)}\n#ap27 .device.hosted:has(.hasvideo) .system{background:#131017}\n/* Кнопки телеграма висят поверх полосы: имя встаёт между ними. */\n#ap27 .device.chrome .miniline .backcall{padding-inline:76px}\n#ap27 .device.chrome .stage.hasmini:has(.detail) .compact .backcall{padding-inline:76px}\n#ap27 .device.chrome .stage.hasmini:has(.detail) .compact .tinyvideo:is(.tl,.tr,.bl,.br,.audioWindow){display:none}\n\n/* Телефон открыт — область наша целиком. Закрыт — под нами страница приложения: видны и\n   нажимаются только экран вызова, листы и свёрнутый звонок. */\n#ap27:not(.closed) .device{pointer-events:auto}\n#ap27.closed .device{background:none}\n#ap27.closed .device .stage{background:none}\n#ap27.closed .background{display:none}\n#ap27.closed .session{pointer-events:auto}\n/* Закрытый телефон на широком экране: списка слева нет — вызов и его итог занимают всю область. */\n#ap27.closed .device.tablet .session{left:0}\n/* Окно свёрнутого звонка не ложится на нижнюю панель приложения. */\n#ap27.closed .device .stage.hasmini .compact .tinyvideo.bl,\n#ap27.closed .device .stage.hasmini .compact .tinyvideo.br{bottom:max(104px,calc(var(--bar) + 14px))}\n#ap27.closed .device .stage.hasmini .compact .tinyvideo.audioWindow.bl,\n#ap27.closed .device .stage.hasmini .compact .tinyvideo.audioWindow.br{bottom:calc(var(--bar) + 14px)}\n\n/* Настоящие кадры камеры на месте постановочных снимков. Свою переднюю камеру человек\n   видит зеркалом, заднюю — как есть. Свет вспышки в кадре уже есть: дорисовывать нечего. */\n#ap27 .stream .vslot{position:absolute;inset:0}\n#ap27 .stream video{display:block;width:100%;height:100%;object-fit:cover;pointer-events:none;background:#191720}\n#ap27 .stream[data-camera=local] video{transform:scaleX(-1)}\n#ap27 .stream.localRear video{transform:none}\n#ap27 .device .stream.localRear:after{content:none}\n\n/* Пока движок связь не измерил, полоски серые. */\n#ap27 .device[data-q=wait] .signal.ok{color:#67616b}\n\n/* Приложение на айфоне: кадры лежат под страницей, и на их месте она прозрачна. */\n#ap27.native .stream video{display:none}\n#ap27.clear .device,#ap27.clear .device .stage,#ap27.clear .device .session,#ap27.clear .device .full.hasvideo,\n#ap27.clear .device .hasvideo .film,#ap27.clear .device .stream,#ap27.clear .device .floatpip{background:none}\n#ap27.clear .background{display:none}\n/* Кнопок телеграма над сценой там нет: фон вызова и кадры идут до самого верха, под часы. */\n#ap27.native .device.hosted.incall:not(:has(.hasmini)) .system{background:none}\n#ap27.native .device.hosted.incall:not(:has(.hasmini)) :is(.stage,.session){overflow:visible}\n#ap27.native .device.hosted.incall:not(:has(.hasmini)) .full{top:calc(-1*var(--strip));padding-top:var(--strip)}\n#ap27.native .device.hosted.incall:not(:has(.hasmini)) .scrim{top:calc(-1*var(--strip))}\n";
var FONT="@font-face{font-family:AmbarMan;src:url(data:font/woff2;base64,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);font-weight:400 800;font-display:swap;unicode-range:U+0400-052F,U+2116}\n@font-face{font-family:AmbarMan;src:url(data:font/woff2;base64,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);font-weight:400 800;font-display:swap;unicode-range:U+0000-00FF,U+2000-206F}\n";
var GLYPHS={"Play":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M5.9 4.13Q5.9 1 8.61 2.6l12.14 7.7q2.74 1.7 0 3.4L8.61 21.4Q5.9 23 5.9 19.87Z\"/>","Square":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M6.62 3.59h10.76q3.03 0 3.03 3.03v10.76q0 3.03-3.03 3.03H6.62q-3.03 0-3.03-3.03V6.62q0-3.03 3.03-3.03Z\"/>","Phone":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M2.18 4.27C3.28 2.45 5.16 1.35 6.54 1.68c.72.17 1.19.75 1.7 1.66l1.5 2.79c.6 1.14.42 2.01-.44 2.91l-1.25 1.32q-.58.59-.12 1.37a15.14 15.14 0 0 0 4.34 4.34q.78.46 1.37-.12l1.32-1.25c.9-.86 1.77-1.04 2.91-.44l2.79 1.5c.91.51 1.49.98 1.66 1.7.33 1.38-.77 3.26-2.59 4.36-2.96 1.79-8.3-.66-12.65-5.01S.39 7.23 2.18 4.27Z\"/>","PhoneCall":"<path d=\"M13 2a9 9 0 0 1 9 9\"/><path d=\"M13 6a5 5 0 0 1 5 5\"/><path d=\"M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384\"/>","PhoneIncoming":"<path d=\"M16 2v6h6\"/><path d=\"m22 2-6 6\"/><path d=\"M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384\"/>","PhoneOutgoing":"<path d=\"m16 8 6-6\"/><path d=\"M22 8V2h-6\"/><path d=\"M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384\"/>","PhoneMissed":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.53\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M3.15 7.28 12 16.16l8.85-8.88M3.15 14.19V7.28h6.91\"/>","PhoneOff":"<path d=\"M10.1 13.9a14 14 0 0 0 3.732 2.668 1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2 18 18 0 0 1-12.728-5.272\"/><path d=\"M22 2 2 22\"/><path d=\"M4.76 13.582A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 .244.473\"/>","Video":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M4.15 5.35h8.22q3.1 0 3.1 3.1v7.1q0 3.1-3.1 3.1H4.15q-3.1 0-3.1-3.1v-7.1q0-3.1 3.1-3.1ZM17 9.65 21.04 6.8Q23 5.46 23 7.85v8.3q0 2.39-1.96 1.05L17 14.35Z\"/>","VideoOff":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.05 8.45q0-1.78 1.04-2.5l12.18 12.17q-.74.53-1.9.53H4.15q-3.1 0-3.1-3.1ZM8.37 5.35h4q3.1 0 3.1 3.1v4.0ZM17 9.65 21.04 6.8Q23 5.46 23 7.85v8.3q0 2.39-1.96 1.05L17 14.35Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M2.95 2.95 21.05 21.05\"/>","Mic":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M8.25 5.2a3.75 3.75 0 0 1 7.5 0v5.7a3.75 3.75 0 0 1-7.5 0Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.86\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M5.12 10.1v.95a6.88 6.88 0 0 0 13.76 0v-.95\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.85\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M12 18v3.6m-3.1 0h6.2\"/>","MicOff":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M8.25 5.17a3.75 3.75 0 0 1 7.5.03v5.7q0 .96-.45 1.73L8.25 5.58ZM8.25 10.96v-.15l3.82 3.84a3.75 3.75 0 0 1-3.82-3.69Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.86\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M5.12 10.1v.95a6.88 6.88 0 0 0 10.34 5.96m2.67-2.85q.75-1.43.75-3.11v-.95\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.85\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M12 18v3.6m-3.1 0h6.2\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M2.95 2.95 21.05 21.05\"/>","User":"<path d=\"M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2\"/><circle cx=\"12\" cy=\"7\" r=\"4\"/>","UserRound":"<circle cx=\"12\" cy=\"8\" r=\"5\"/><path d=\"M20 21a8 8 0 0 0-16 0\"/>","UsersRound":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M4.779999999999999 8.15a4.32 4.32 0 1 0 8.64 0a4.32 4.32 0 1 0 -8.64 0ZM1.05 19.19c0-3.05 3.84-5.32 8.05-5.32s8.05 2.27 8.05 5.32c0 1.03-.63 1.57-1.86 1.57H2.91c-1.23 0-1.86-.54-1.86-1.57ZM14 4.81c3.21-1.22 6.16.58 6.16 3.72 0 2.81-2.6 4.61-5.95 3.71a6.42 6.42 0 0 0-.21-7.43ZM15.69 14c3.95-.33 7.51 1.8 7.51 4.64 0 1.12-.68 1.61-1.75 1.61h-2.76q.83-3.35-3-6.25Z\"/>","ContactRound":"<path d=\"M16 2v2\"/><path d=\"M17.915 22a6 6 0 0 0-12 0\"/><path d=\"M8 2v2\"/><circle cx=\"12\" cy=\"12\" r=\"4\"/><rect x=\"3\" y=\"4\" width=\"18\" height=\"18\" rx=\"2\"/>","Star":"<path d=\"M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z\"/>","StarOff":"<path d=\"m10.344 4.688 1.181-2.393a.53.53 0 0 1 .95 0l2.31 4.679a2.12 2.12 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.237 3.152\"/><path d=\"m17.945 17.945.43 2.505a.53.53 0 0 1-.771.56l-4.618-2.428a2.12 2.12 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.12 2.12 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a8 8 0 0 0 .4-.099\"/><path d=\"m2 2 20 20\"/>","CarFront":"<path d=\"m21 8-2 2-1.5-3.7A2 2 0 0 0 15.646 5H8.4a2 2 0 0 0-1.903 1.257L5 10 3 8\"/><path d=\"M7 14h.01\"/><path d=\"M17 14h.01\"/><rect width=\"18\" height=\"8\" x=\"3\" y=\"10\" rx=\"2\"/><path d=\"M5 18v2\"/><path d=\"M19 18v2\"/>","Tablet":"<rect width=\"16\" height=\"20\" x=\"4\" y=\"2\" rx=\"2\" ry=\"2\"/><line x1=\"12\" x2=\"12.01\" y1=\"18\" y2=\"18\"/>","Headset":"<path d=\"M3 11h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5Zm0 0a9 9 0 1 1 18 0m0 0v5a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3Z\"/><path d=\"M21 16v2a4 4 0 0 1-4 4h-5\"/>","Headphones":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.95\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M2.35 16v-4.3a9.65 9.65 0 0 1 19.3 0V16\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.38 14.82q0-3.12 3.11-3.12h.85q2.76 0 2.76 2.76v4.81Q8.1 22 5.34 22h-.85q-3.11 0-3.11-3.12Zm21.24 0q0-3.12-3.11-3.12h-.85q-2.76 0-2.76 2.76v4.81Q15.9 22 18.66 22h.85q3.11 0 3.11-3.12Z\"/>","Monitor":"<rect width=\"20\" height=\"14\" x=\"2\" y=\"3\" rx=\"2\"/><line x1=\"8\" x2=\"16\" y1=\"21\" y2=\"21\"/><line x1=\"12\" x2=\"12\" y1=\"17\" y2=\"21\"/>","Smartphone":"<rect width=\"14\" height=\"20\" x=\"5\" y=\"2\" rx=\"2\" ry=\"2\"/><path d=\"M12 18h.01\"/>","Bluetooth":"<path d=\"m7 7 10 10-5 5V2l5 5L7 17\"/>","WifiOff":"<path d=\"M12 20h.01\"/><path d=\"M8.5 16.429a5 5 0 0 1 7 0\"/><path d=\"M5 12.859a10 10 0 0 1 5.17-2.69\"/><path d=\"M19 12.859a10 10 0 0 0-2.007-1.523\"/><path d=\"M2 8.82a15 15 0 0 1 4.177-2.643\"/><path d=\"M22 8.82a15 15 0 0 0-11.288-3.764\"/><path d=\"m2 2 20 20\"/>","Volume2":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M2.95 8.25h2.1a1.8 1.8 0 0 0 1.21-.48l4.08-3.63C11.3 3.3 12.22 3.66 12.22 5v14c0 1.34-.92 1.7-1.88.86l-4.08-3.63a1.8 1.8 0 0 0-1.21-.48h-2.1Q1 15.75 1 13.77v-3.54q0-1.98 1.95-1.98Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.85\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M15.35 8.98a4.6 4.6 0 0 1 0 6.04\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.9\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M18.62 5.88a9.12 9.12 0 0 1 0 12.24\"/>","VolumeX":"<path d=\"M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z\"/><line x1=\"22\" x2=\"16\" y1=\"9\" y2=\"15\"/><line x1=\"16\" x2=\"22\" y1=\"9\" y2=\"15\"/>","Plus":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.17\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M3.55 12h16.9M12 3.55v16.9\"/>","X":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.15\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M5.25 5.25 18.75 18.75m0-13.5-13.5 13.5\"/>","ChevronDown":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.35\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M4.8 8.65 12 15.85l7.2-7.2\"/>","ChevronUp":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.35\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M4.8 15.35 12 8.15l7.2 7.2\"/>","ChevronLeft":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.35\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M14.95 4.65 7.6 12l7.35 7.35\"/>","ChevronRight":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.35\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M9.05 4.65 16.4 12l-7.35 7.35\"/>","Search":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.14\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M2.8500000000000005 10.47a7.62 7.62 0 1 0 15.24 0a7.62 7.62 0 1 0 -15.24 0ZM16.03 16.03l5.02 5.02\"/>","Ellipsis":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M3.7199999999999998 12a1.83 1.83 0 1 0 3.66 0a1.83 1.83 0 1 0 -3.66 0ZM10.17 12a1.83 1.83 0 1 0 3.66 0a1.83 1.83 0 1 0 -3.66 0ZM16.619999999999997 12a1.83 1.83 0 1 0 3.66 0a1.83 1.83 0 1 0 -3.66 0Z\"/>","ArrowDownLeft":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.45\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M19 5 5.3 18.7m0-10.2v10.2h10.2\"/>","ArrowUpRight":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.45\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M5 19 18.7 5.3M8.5 5.3h10.2v10.2\"/>","ArrowLeft":"<path d=\"m12 19-7-7 7-7\"/><path d=\"M19 12H5\"/>","ArrowRight":"<path d=\"M5 12h14\"/><path d=\"m12 5 7 7-7 7\"/>","LockKeyhole":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M7.72 9V7a4.28 4.28 0 0 1 8.56 0v2h.88q2.29 0 2.29 2.29v7.88q0 2.29-2.29 2.29H6.84q-2.29 0-2.29-2.29v-7.88Q4.55 9 6.84 9Zm1.9 0h4.76V7a2.38 2.38 0 0 0-4.76 0Zm1.4 6.28v1.98a.98.98 0 0 0 1.96 0v-1.98a1.72 1.72 0 1 0-1.96 0Z\"/>","ShieldCheck":"<path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\"/><path d=\"m9 12 2 2 4-4\"/>","ShieldAlert":"<path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\"/><path d=\"M12 8v4\"/><path d=\"M12 16h.01\"/>","LockKeyholeOpen":"<circle cx=\"12\" cy=\"16\" r=\"1\"/><rect width=\"18\" height=\"12\" x=\"3\" y=\"10\" rx=\"2\"/><path d=\"M7 10V7a5 5 0 0 1 9.33-2.5\"/>","GripHorizontal":"<circle cx=\"12\" cy=\"9\" r=\"1\"/><circle cx=\"19\" cy=\"9\" r=\"1\"/><circle cx=\"5\" cy=\"9\" r=\"1\"/><circle cx=\"12\" cy=\"15\" r=\"1\"/><circle cx=\"19\" cy=\"15\" r=\"1\"/><circle cx=\"5\" cy=\"15\" r=\"1\"/>","Check":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.64\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M4 12.25 9.22 17.5 20.15 6.3\"/>","CheckCheck":"<path d=\"M18 6 7 17l-5-5\"/><path d=\"m22 10-7.5 7.5L13 16\"/>","CircleCheck":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"m9 12 2 2 4-4\"/>","Info":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M12 16v-4\"/><path d=\"M12 8h.01\"/>","SwitchCamera":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.05\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M3.04 10.21C3.94 5.97 7.62 2.94 11.92 2.94c3.89 0 7.33 2.49 8.57 5.94M20.67 4.37V9.1h-4.73M20.96 13.79C20.06 18.03 16.38 21.06 12.08 21.06c-3.89 0-7.33-2.49-8.57-5.94M3.33 19.63V14.9h4.73\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M9.18 12a2.82 2.82 0 1 0 5.64 0a2.82 2.82 0 1 0 -5.64 0Z\"/>","Sun":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.9\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M12 1.5v2.2m0 16.6v2.2M1.5 12h2.2m16.6 0h2.2M4.57 4.57l1.56 1.56m11.74 11.74 1.56 1.56m-14.86 0 1.56-1.56M17.87 6.13l1.56-1.56\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M6.25 12a5.75 5.75 0 1 0 11.5 0a5.75 5.75 0 1 0 -11.5 0Z\"/>","Moon":"<path d=\"M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401\"/>","Flashlight":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M6 2.8q0-1.37 1.62-1.37h8.76Q18 1.43 18 2.8ZM6 4.1h12v1.45q0 .82-.5 1.57l-1.99 2.77a2 2 0 0 0-.36 1.16v9.14a2 2 0 0 1-2 2h-2.3a2 2 0 0 1-2-2v-9.14a2 2 0 0 0-.36-1.16L6.5 7.12Q6 6.37 6 5.55ZM10.86 12a1.14 1.14 0 0 1 2.28 0v2.5a1.14 1.14 0 0 1-2.28 0Z\"/>","FlashlightOff":"<path d=\"M11.652 6H18\"/><path d=\"M12 13v1\"/><path d=\"M16 16v4a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-8a4 4 0 0 0-.8-2.4l-.6-.8A3 3 0 0 1 6 7V6\"/><path d=\"m2 2 20 20\"/><path d=\"M7.649 2H17a1 1 0 0 1 1 1v4a3 3 0 0 1-.6 1.8l-.6.8a4 4 0 0 0-.55 1.007\"/>","MessageCircle":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M12 2.83C5.81 2.83 1 6.73 1 11.9c0 2.61 1.21 4.8 3.36 6.46.38.29-.3 1.52-1.44 2.77-.37.41-.19.86.34.83 1.94-.13 4.05-.83 5.22-1.6 1.1.28 2.29.43 3.52.43 6.19 0 11-3.77 11-8.89S18.19 2.83 12 2.83ZM6.47 11.86a1.21 1.21 0 1 0 2.42 0a1.21 1.21 0 1 0 -2.42 0ZM10.79 11.86a1.21 1.21 0 1 0 2.42 0a1.21 1.21 0 1 0 -2.42 0ZM15.11 11.86a1.21 1.21 0 1 0 2.42 0a1.21 1.21 0 1 0 -2.42 0Z\"/>","Reply":"<path d=\"M20 18v-2a4 4 0 0 0-4-4H4\"/><path d=\"m9 17-5-5 5-5\"/>","AudioLines":"<path d=\"M2 10v3\"/><path d=\"M6 6v11\"/><path d=\"M10 3v18\"/><path d=\"M14 8v7\"/><path d=\"M18 5v13\"/><path d=\"M22 10v3\"/>","Loader":"<path d=\"M12 2v4\"/><path d=\"m16.2 7.8 2.9-2.9\"/><path d=\"M18 12h4\"/><path d=\"m16.2 16.2 2.9 2.9\"/><path d=\"M12 18v4\"/><path d=\"m4.9 19.1 2.9-2.9\"/><path d=\"M2 12h4\"/><path d=\"m4.9 4.9 2.9 2.9\"/>","CircleAlert":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><line x1=\"12\" x2=\"12\" y1=\"8\" y2=\"12\"/><line x1=\"12\" x2=\"12.01\" y1=\"16\" y2=\"16\"/>","PhoneForwarded":"<path d=\"M14 6h8\"/><path d=\"m18 2 4 4-4 4\"/><path d=\"M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384\"/>","Pencil":"<path d=\"M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z\"/><path d=\"m15 5 4 4\"/>","History":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.75 12a10.25 10.25 0 1 0 20.5 0a10.25 10.25 0 1 0 -20.5 0ZM11.02 6.13a.98.98 0 0 1 1.96 0v5.36l3.45 2.14a.98.98 0 1 1-1.03 1.67l-3.94-2.46a.97.97 0 0 1-.44-.82Z\"/>","Clock3":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M12 6v6h4\"/>","RotateCw":"<path d=\"M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8\"/><path d=\"M21 3v5h-5\"/>","CircleSlash2":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M22 2 2 22\"/>","Maximize2":"<path d=\"M15 3h6v6\"/><path d=\"m21 3-7 7\"/><path d=\"m3 21 7-7\"/><path d=\"M9 21H3v-6\"/>","Minimize2":"<path d=\"m14 10 7-7\"/><path d=\"M20 10h-6V4\"/><path d=\"m3 21 7-7\"/><path d=\"M4 14h6v6\"/>","Zap":"<path d=\"M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z\"/>","Settings2":"<path d=\"M14 17H5\"/><path d=\"M19 7h-9\"/><circle cx=\"17\" cy=\"17\" r=\"3\"/><circle cx=\"7\" cy=\"7\" r=\"3\"/>","SlidersHorizontal":"<path d=\"M10 5H3\"/><path d=\"M12 19H3\"/><path d=\"M14 3v4\"/><path d=\"M16 17v4\"/><path d=\"M21 12h-9\"/><path d=\"M21 19h-5\"/><path d=\"M21 5h-7\"/><path d=\"M8 10v4\"/><path d=\"M8 12H3\"/>","Bell":"<path d=\"M10.268 21a2 2 0 0 0 3.464 0\"/><path d=\"M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326\"/>","CalendarDays":"<path d=\"M8 2v4\"/><path d=\"M16 2v4\"/><rect width=\"18\" height=\"18\" x=\"3\" y=\"4\" rx=\"2\"/><path d=\"M3 10h18\"/><path d=\"M8 14h.01\"/><path d=\"M12 14h.01\"/><path d=\"M16 14h.01\"/><path d=\"M8 18h.01\"/><path d=\"M12 18h.01\"/><path d=\"M16 18h.01\"/>","Camera":"<path d=\"M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z\"/><circle cx=\"12\" cy=\"13\" r=\"3\"/>","Lightbulb":"<path d=\"M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5\"/><path d=\"M9 18h6\"/><path d=\"M10 22h4\"/>","Speaker":"<rect width=\"16\" height=\"20\" x=\"4\" y=\"2\" rx=\"2\"/><path d=\"M12 6h.01\"/><circle cx=\"12\" cy=\"14\" r=\"4\"/><path d=\"M12 14h.01\"/>","Ban":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M4.929 4.929 19.07 19.071\"/>","EyeOff":"<path d=\"M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49\"/><path d=\"M14.084 14.158a3 3 0 0 1-4.242-4.242\"/><path d=\"M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143\"/><path d=\"m2 2 20 20\"/>","Grid2x2":"<path d=\"M12 3v18\"/><path d=\"M3 12h18\"/><rect x=\"3\" y=\"3\" width=\"18\" height=\"18\" rx=\"2\"/>","CheckCircle2":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"m9 12 2 2 4-4\"/>","MoveDown":"<path d=\"M8 18L12 22L16 18\"/><path d=\"M12 2V22\"/>","MoveUp":"<path d=\"M8 6L12 2L16 6\"/><path d=\"M12 2V22\"/>","Signal":"<path d=\"M2 20h.01\"/><path d=\"M7 20v-4\"/><path d=\"M12 20v-8\"/><path d=\"M17 20V8\"/><path d=\"M22 4v16\"/>","SignalLow":"<path d=\"M2 20h.01\"/><path d=\"M7 20v-4\"/>","Dot":"<circle cx=\"12.1\" cy=\"12.1\" r=\"1\"/>","ListFilter":"<path d=\"M2 5h20\"/><path d=\"M6 12h12\"/><path d=\"M9 19h6\"/>","Bookmark":"<path d=\"M17 3a2 2 0 0 1 2 2v15a1 1 0 0 1-1.496.868l-4.512-2.578a2 2 0 0 0-1.984 0l-4.512 2.578A1 1 0 0 1 5 20V5a2 2 0 0 1 2-2z\"/>","Send":"<path d=\"M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z\"/><path d=\"m21.854 2.147-10.94 10.939\"/>","TriangleAlert":"<path d=\"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3\"/><path d=\"M12 9v4\"/><path d=\"M12 17h.01\"/>","ZoomIn":"<circle cx=\"11\" cy=\"11\" r=\"8\"/><line x1=\"21\" x2=\"16.65\" y1=\"21\" y2=\"16.65\"/><line x1=\"11\" x2=\"11\" y1=\"8\" y2=\"14\"/><line x1=\"8\" x2=\"14\" y1=\"11\" y2=\"11\"/>","Columns2":"<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/><path d=\"M12 3v18\"/>","MessageSquare":"<path d=\"M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z\"/>","PlusCircle":"<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M8 12h8\"/><path d=\"M12 8v8\"/>","CircleUserRound":"<path d=\"M17.925 20.056a6 6 0 0 0-11.851.001\"/><circle cx=\"12\" cy=\"11\" r=\"4\"/><circle cx=\"12\" cy=\"12\" r=\"10\"/>","UserRoundSearch":"<circle cx=\"10\" cy=\"8\" r=\"5\"/><path d=\"M2 21a8 8 0 0 1 10.434-7.62\"/><circle cx=\"18\" cy=\"18\" r=\"3\"/><path d=\"m22 22-1.9-1.9\"/>","RefreshCw":"<path d=\"M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8\"/><path d=\"M21 3v5h-5\"/><path d=\"M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16\"/><path d=\"M8 16H3v5\"/>","Hand":"<path d=\"M18 11V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2\"/><path d=\"M14 10V4a2 2 0 0 0-2-2a2 2 0 0 0-2 2v2\"/><path d=\"M10 10.5V6a2 2 0 0 0-2-2a2 2 0 0 0-2 2v8\"/><path d=\"M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15\"/>","MapPin":"<path d=\"M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0\"/><circle cx=\"12\" cy=\"10\" r=\"3\"/>","List":"<path d=\"M3 5h.01\"/><path d=\"M3 12h.01\"/><path d=\"M3 19h.01\"/><path d=\"M8 5h13\"/><path d=\"M8 12h13\"/><path d=\"M8 19h13\"/>","Music2":"<circle cx=\"8\" cy=\"18\" r=\"4\"/><path d=\"M12 18V2l7 4\"/>","Equal":"<line x1=\"5\" x2=\"19\" y1=\"9\" y2=\"9\"/><line x1=\"5\" x2=\"19\" y1=\"15\" y2=\"15\"/>","BatteryFull":"<path d=\"M10 10v4\"/><path d=\"M14 10v4\"/><path d=\"M22 14v-4\"/><path d=\"M6 10v4\"/><rect x=\"2\" y=\"6\" width=\"16\" height=\"12\" rx=\"2\"/>","Wifi":"<path d=\"M12 20h.01\"/><path d=\"M2 8.82a15 15 0 0 1 20 0\"/><path d=\"M5 12.859a10 10 0 0 1 14 0\"/><path d=\"M8.5 16.429a5 5 0 0 1 7 0\"/>","BadgeCheck":"<path d=\"M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z\"/><path d=\"m9 12 2 2 4-4\"/>","ShieldQuestion":"<path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\"/><path d=\"M9.1 9a3 3 0 0 1 5.82 1c0 2-3 3-3 3\"/><path d=\"M12 17h.01\"/>","ArrowDownToLine":"<path d=\"M12 17V3\"/><path d=\"m6 11 6 6 6-6\"/><path d=\"M19 21H5\"/>","SquareStack":"<path d=\"M4 10c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h4c1.1 0 2 .9 2 2\"/><path d=\"M10 16c-1.1 0-2-.9-2-2v-4c0-1.1.9-2 2-2h4c1.1 0 2 .9 2 2\"/><rect width=\"8\" height=\"8\" x=\"14\" y=\"14\" rx=\"2\"/>","ArrowLeftRight":"<path d=\"M8 3 4 7l4 4\"/><path d=\"M4 7h16\"/><path d=\"m16 21 4-4-4-4\"/><path d=\"M20 17H4\"/>","Mic2":"<path d=\"m11 7.601-5.994 8.19a1 1 0 0 0 .1 1.298l.817.818a1 1 0 0 0 1.314.087L15.09 12\"/><path d=\"M16.5 21.174C15.5 20.5 14.372 20 13 20c-2.058 0-3.928 2.356-6 2-2.072-.356-2.775-3.369-1.5-4.5\"/><circle cx=\"16\" cy=\"7\" r=\"5\"/>","PanelLeftClose":"<rect width=\"18\" height=\"18\" x=\"3\" y=\"3\" rx=\"2\"/><path d=\"M9 3v18\"/><path d=\"m16 15-3-3 3-3\"/>","Expand":"<path d=\"m15 15 6 6\"/><path d=\"m15 9 6-6\"/><path d=\"M21 16v5h-5\"/><path d=\"M21 8V3h-5\"/><path d=\"M3 16v5h5\"/><path d=\"m3 21 6-6\"/><path d=\"M3 8V3h5\"/><path d=\"M9 9 3 3\"/>","Shrink":"<path d=\"m15 15 6 6m-6-6v4.8m0-4.8h4.8\"/><path d=\"M9 19.8V15m0 0H4.2M9 15l-6 6\"/><path d=\"M15 4.2V9m0 0h4.8M15 9l6-6\"/><path d=\"M9 4.2V9m0 0H4.2M9 9 3 3\"/>","MoreHorizontal":"<circle cx=\"12\" cy=\"12\" r=\"1\"/><circle cx=\"19\" cy=\"12\" r=\"1\"/><circle cx=\"5\" cy=\"12\" r=\"1\"/>","SmartphoneNfc":"<rect width=\"7\" height=\"12\" x=\"2\" y=\"6\" rx=\"1\"/><path d=\"M13 8.32a7.43 7.43 0 0 1 0 7.36\"/><path d=\"M16.46 6.21a11.76 11.76 0 0 1 0 11.58\"/><path d=\"M19.91 4.1a15.91 15.91 0 0 1 .01 15.8\"/>","Radio":"<path d=\"M16.247 7.761a6 6 0 0 1 0 8.478\"/><path d=\"M19.075 4.933a10 10 0 0 1 0 14.134\"/><path d=\"M4.925 19.067a10 10 0 0 1 0-14.134\"/><path d=\"M7.753 16.239a6 6 0 0 1 0-8.478\"/><circle cx=\"12\" cy=\"12\" r=\"2\"/>","Waves":"<path d=\"M2 6c.6.5 1.2 1 2.5 1C7 7 7 5 9.5 5c2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1\"/><path d=\"M2 12c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1\"/><path d=\"M2 18c.6.5 1.2 1 2.5 1 2.5 0 2.5-2 5-2 2.6 0 2.4 2 5 2 2.5 0 2.5-2 5-2 1.3 0 1.9.5 2.5 1\"/>","Circle":"<circle cx=\"12\" cy=\"12\" r=\"10\"/>","EllipsisVertical":"<circle cx=\"12\" cy=\"12\" r=\"1\"/><circle cx=\"12\" cy=\"5\" r=\"1\"/><circle cx=\"12\" cy=\"19\" r=\"1\"/>","TabletSmartphone":"<rect width=\"10\" height=\"14\" x=\"3\" y=\"8\" rx=\"2\"/><path d=\"M5 4a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2h-2.4\"/><path d=\"M8 18h.01\"/>","DriverMark":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M3.3 10.37 5.12 5.6q.75-1.95 2.96-1.95h7.84q2.21 0 2.96 1.95l1.82 4.77q1.7 1.11 1.7 3.04v3.53q0 .95-.96 1.18v1.13q0 1.18-1.16 1.18h-1.84q-1.14 0-1.14-1.18v-1.12H6.7v1.12q0 1.18-1.14 1.18H3.72q-1.16 0-1.16-1.18v-1.13q-.96-.23-.96-1.18v-3.53q0-1.93 1.7-3.04ZM5.47 9.84h13.06l-1.35-3.52q-.31-.81-1.3-.81H8.12q-.99 0-1.3.81ZM4.19 14.04a1.42 1.42 0 1 0 2.84 0a1.42 1.42 0 1 0 -2.84 0ZM16.97 14.04a1.42 1.42 0 1 0 2.84 0a1.42 1.42 0 1 0 -2.84 0Z\"/>","OperatorMark":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.08\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M2.55 13.5v-2.67a9.45 9.45 0 0 1 18.9 0v3.4M20.9 15.92q0 5.08-6.44 5.08\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.33 12.35q0-2.34 2.41-2.34h1.64q2 0 2 2.01v4.48q0 1.88-2 1.88H4.1q-2.77 0-2.77-2.65Zm21.34 0q0-2.34-2.41-2.34h-1.64q-2 0-2 2.01v4.48q0 1.88 2 1.88h1.28q2.77 0 2.77-2.65ZM9.7 21q0-1.57 1.65-1.57h2.5q1.63 0 1.63 1.57t-1.63 1.57h-2.5Q9.7 22.57 9.7 21Z\"/>","SeniorMark":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M10.84 2.92q1.16-2.67 2.32 0l2.27 5.05 5.66.6q2.66.3.69 2.14l-4.17 3.89 1.16 5.56q.49 2.57-1.8 1.32L12 18.63l-4.97 2.85q-2.29 1.25-1.8-1.32l1.16-5.56-4.17-3.89q-1.97-1.84.69-2.14l5.66-.6Z\"/>","AudioRoute":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M5.12 17.7a9.48 9.48 0 1 1 13.76 0M7.94 14.72a5.38 5.38 0 1 1 8.12 0\"/><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M11.24 13.03q.76-1.11 1.52 0l5.56 8.05q.74 1.17-.67 1.17H6.35q-1.41 0-.67-1.17Z\"/>","Pods":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.05 6.77C1.05 4.1 3.1 2.45 5.94 2.31 8.67 2.18 10.74 3.59 10.97 6.22c.19 2.14-.78 3.58-2.65 4.04-.73.18-1.42.1-1.88.05l2.63 9.04a1.69 1.69 0 0 1-3.24.95L2.65 10.05C1.57 9.3 1.05 8.17 1.05 6.77ZM2.72 6.59q.06-.7.68-.71.72.01.81.65l.18 1.33q.07.74-.65.78-.71.03-.84-.62ZM8.1 4.82a.78.78 0 0 1 1.5-.36l.4 1.9a.78.78 0 0 1-1.5.36Z\"/><g transform=\"translate(24 0) scale(-1 1)\"><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.05 6.77C1.05 4.1 3.1 2.45 5.94 2.31 8.67 2.18 10.74 3.59 10.97 6.22c.19 2.14-.78 3.58-2.65 4.04-.73.18-1.42.1-1.88.05l2.63 9.04a1.69 1.69 0 0 1-3.24.95L2.65 10.05C1.57 9.3 1.05 8.17 1.05 6.77ZM2.72 6.59q.06-.7.68-.71.72.01.81.65l.18 1.33q.07.74-.65.78-.71.03-.84-.62ZM8.1 4.82a.78.78 0 0 1 1.5-.36l.4 1.9a.78.78 0 0 1-1.5.36Z\"/></g>","Earpiece":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2.05\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M8.2 1.85h7.6q2.85 0 2.85 2.85v14.6q0 2.85-2.85 2.85H8.2q-2.85 0-2.85-2.85V4.7q0-2.85 2.85-2.85Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.65\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M10.45 4.55h3.1m-3.74 14.72h4.38\"/>","EndCall":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M12 7.05C5.89 7.05.8 9.39.8 13.2c0 1.4.52 2.88 1.32 3.42.62.42 1.29.4 2.1.15l2.75-.89q1.5-.48 1.5-1.93v-1.86c0-.57.31-.91.87-1.02a13.3 13.3 0 0 1 5.32 0c.56.11.87.45.87 1.02v1.86q0 1.45 1.5 1.93l2.75.89c.81.25 1.48.27 2.1-.15.8-.54 1.32-2.02 1.32-3.42 0-3.81-5.09-6.15-11.2-6.15Z\"/>","VideoLock":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M1.05 8.45q0-3.1 3.1-3.1h8.22q3.1 0 3.1 3.1v1.7q-2.42 1.15-2.42 4.12v.49q-1.6.73-1.6 2.82v1.07h-7.3q-3.1 0-3.1-3.1ZM17 9.65 21.04 6.8Q23 5.46 23 7.85v6.38l-1.14-.78q-.37-3.45-4.86-3.45Z\"/><g class=\"videoPadlock\"><path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M13 17.5q0-1.55 1.55-1.55h5.65q1.55 0 1.55 1.55v3.24q0 1.55-1.55 1.55h-5.65Q13 22.29 13 20.74Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.65\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M15.05 16.3v-1.85a2.33 2.33 0 0 1 4.66 0v1.85\"/></g>","Loudspeaker":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M2.95 8.25h2.1a1.8 1.8 0 0 0 1.21-.48l4.08-3.63C11.3 3.3 12.22 3.66 12.22 5v14c0 1.34-.92 1.7-1.88.86l-4.08-3.63a1.8 1.8 0 0 0-1.21-.48h-2.1Q1 15.75 1 13.77v-3.54q0-1.98 1.95-1.98Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.72\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M14.75 9.48a3.93 3.93 0 0 1 0 5.04M17.42 6.89a7.7 7.7 0 0 1 0 10.22M20.02 4.34a11.55 11.55 0 0 1 0 15.32\"/>","FlashlightOn":"<path fill=\"currentColor\" fill-rule=\"evenodd\" stroke=\"none\" d=\"M6 4.1h12v1.45q0 .82-.5 1.57l-1.99 2.77a2 2 0 0 0-.36 1.16v9.14a2 2 0 0 1-2 2h-2.3a2 2 0 0 1-2-2v-9.14a2 2 0 0 0-.36-1.16L6.5 7.12Q6 6.37 6 5.55ZM10.86 12a1.14 1.14 0 0 1 2.28 0v2.5a1.14 1.14 0 0 1-2.28 0Z\"/><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M4.45 2.44 3.1 1.3M12 1v1.3m7.55.14L20.9 1.3\"/>","KeyPrivacy":"<path fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" d=\"M7.5 10V7.2a4.5 4.5 0 1 1 9 0V10M7 10h10q2.6 0 2.6 2.6v6q0 2.6-2.6 2.6H7q-2.6 0-2.6-2.6v-6Q4.4 10 7 10ZM12 14.3v2.55\"/>"};
var SHELL="<div id=\"ap27\" class=\"closed\"><i class=\"ctprobe\"></i><div class=\"device hosted\"><div class=\"system\"></div><div class=\"stage\"><div class=\"background\"></div><div class=\"compact\"></div><div class=\"session\" hidden></div><div class=\"layers\"></div><div class=\"notice\" role=\"status\" aria-live=\"polite\"></div></div></div><div class=\"vpark\" hidden></div></div>";
var made=null;
function mount(opts){
if(made)return made;
opts=opts||{};
var hostEl=document.createElement('div');hostEl.id='ambarCalls';
var shadow=hostEl.attachShadow({mode:'open'});
shadow.innerHTML='<style>'+CSS+'</style>'+SHELL;
if(!document.getElementById('ambarCallsFont')){var f=document.createElement('style');f.id='ambarCallsFont';f.textContent=FONT;document.head.appendChild(f);}
(opts.parent||document.body).appendChild(hostEl);
return made=instance(hostEl,shadow,opts);
}
function instance(hostEl,shadow,opts){
const INLINE=false,glyphs=GLYPHS;
/* AMBAR Phone. Pure decisions. No transport, persistence, demo data or DOM. */
const PhoneCore=(()=>{
  const canVideo=(role,peer)=>!!peer&&role==='star'&&['star','driver'].includes(peer.role)
  function route(peer){
    if(!peer||peer.allowed===false) return 'forbidden'
    if(peer.online===true) return 'online'
    if(peer.pushAvailable===true) return 'native'
    return peer.tg===true?'telegram':'offline'
  }
  function missed(r){return r.dir==='in'&&['timeout','declined'].includes(r.result)}
  function history(rows,filter=()=>true){
    const unique=new Map()
    for(const r of rows) if(r.id!=null&&!unique.has(r.id)) unique.set(r.id,r)
    const src=[...unique.values()].sort((a,b)=>b.seq-a.seq).slice(0,12)
    let groups=[],prev, count=0
    for(const r of src){
      if(!filter(r)){prev=null;continue}
      const isMiss=missed(r)
      if(isMiss)count++
      if(!prev||prev.key!==r.key||prev.day!==r.day||prev.dir!==r.dir||prev.result!==r.result||prev.kind!==r.kind) groups.push({...r,miss:isMiss,n:1})
      else groups.at(-1).n++
      prev=r
    }
    return {src,groups,count}
  }
  function unread(rows,seen){return history(rows).src.filter(r=>missed(r)&&!seen.has(r.id))}
  const blank=()=>({id:null,phase:'idle',muted:false,quiet:false,cam:false,remote:false,back:false,torch:false,torchLevel:0,light:0,grant:false,swap:false,link:'ok',mini:false,connectedAt:null,keys:null,e2eeActive:false})
  function transition(s,e){
    if(e.type==='start'){
      if(s.phase!=='idle' || !e.id || !e.peer || !['in','out'].includes(e.dir))return s
      if(e.dir==='out'&&['offline','forbidden'].includes(route(e.peer)))return s
      if(e.dir==='in'&&e.peer.allowed===false)return s
      const video=e.video===true&&(e.dir==='out'?canVideo(e.role,e.peer):canVideo(e.peer.role,{role:e.role}))
      return {...blank(),role:e.role,id:e.id,peer:e.peer,requested:!!video,dir:e.dir,phase:e.dir==='in'?'ring':'dial',grant:e.role!=='driver'||e.peer.role==='star',via:e.dir==='out'?route(e.peer):null}
    }
    if(!s.id||e.id!==s.id)return s
    if(e.type==='end')return blank()
    if(e.type==='accept'&&s.phase==='ring')return {...s,phase:'joining'}
    if(e.type==='mini'&&s.phase!=='ring')return {...s,mini:e.value===true,...(e.value===true?{torch:false,torchLevel:0,light:0}:{})}
    if(e.type==='mute'&&s.phase!=='ring')return {...s,muted:e.value===true}
    if(e.type==='connected'&&['joining','dial'].includes(s.phase)&&Number.isFinite(e.at))return {...s,phase:'live',connectedAt:e.at}
    if(s.phase!=='live')return s
    switch(e.type){
      case 'peerMute':return {...s,quiet:e.value===true}
      case 'link':return ['ok','weak','lost'].includes(e.value)?{...s,link:e.value,...(e.value==='lost'?{keys:null,e2eeActive:false,torch:false,torchLevel:0,light:0,back:false,cam:false,remote:false,swap:false,grant:s.role!=='driver'||s.peer.role==='star'}:{})}:s
      case 'keys':{
        const keys=s.link!=='lost'&&e.confirmed===true&&Array.isArray(e.value)&&e.value.length===4&&
          e.value.every(x=>typeof x==='string'&&x.trim().length)?e.value.slice():null
        return {...s,keys,e2eeActive:!!keys&&e.e2eeActive===true}
      }
      case 'grant':if(s.role==='driver'&&s.peer.role==='op')return e.value===true&&s.link!=='lost'?{...s,grant:true}:{...s,grant:false,cam:false,swap:false,back:false,torch:false,torchLevel:0,light:0};break
      case 'localTrack':return e.value===true?(s.link!=='lost'&&s.grant&&e.consent===true?{...s,cam:true}:s):{...s,cam:false,back:false,light:0,torch:false,torchLevel:0,swap:false}
      case 'peerTrack':if(s.link==='lost'||(s.role==='driver'&&s.peer.role==='driver'))return s;return {...s,remote:e.value===true,swap:s.swap&&e.value===true}
      case 'swap':if(s.cam&&s.remote)return {...s,swap:!s.swap};break
      case 'flip':if(s.cam)return {...s,back:!s.back,torch:false,torchLevel:0,light:0};break
      case 'torch':{
        if(!s.cam||!s.back||s.mini||e.available!==true)return s
        const level=Number.isFinite(e.value)?Math.max(0,Math.min(100,Math.round(e.value))):e.value===true?50:0
        return {...s,torch:level>0,torchLevel:level}
      }
      case 'light':if(s.cam&&!s.mini&&!s.back&&Number.isFinite(e.value))return {...s,light:Math.min(100,Math.max(0,e.value))};break
    }
    return s
  }
  function clock(n){
    n=Number.isFinite(n)?Math.max(0,Math.floor(n)):0
    return [n>=3600?Math.floor(n/3600):null,Math.floor(n/60)%60,n%60].filter(v=>v!==null).map(v=>String(v).padStart(2,'0')).join(':')
  }
  function levels(s,local,remote){
    const allow=s.phase==='live'&&s.link!=='lost'
    const norm=n=>Number.isFinite(n)?Math.min(1,Math.max(0,n)):0
    return [allow&&!s.muted?norm(local):0,allow&&!s.quiet?norm(remote):0]
  }
  return {canVideo,route,missed,history,unread,blank,transition,clock,levels}
})()
if(typeof module!=='undefined'&&module.exports)module.exports=PhoneCore

;
const root=shadow.getElementById('ap27'), $=q=>root.querySelector(q), $$=q=>Array.from(root.querySelectorAll(q))
const C=PhoneCore
// Звуки эталона в приложение не идут: проигрыватель у движка один.
const T={play(){},stop(){},loop(){},enable(){},setRingtone(){}}
const dev=$('.device'),stage=$('.stage'),bg=$('.background'),box=$('.session'),layers=$('.layers')
const motionQuery=matchMedia('(prefers-reduced-motion: reduce)'),reduce={matches:motionQuery.matches},host=true
const hooks=opts.hooks||{}
const engine=()=>{try{return opts.engine?opts.engine():null}catch(e){return null}}
// Приложение STAR на айфоне: звонит оно само (см. конец vendor/ambar-call.js). Входящий там показывает
// система, кадры камеры — приложение под прозрачной страницей, а у голоса есть настоящий выбор, куда идти.
const NATIVE=!!(window.AmbarCall&&window.AmbarCall.native)
root.classList.toggle('native',NATIVE)
const icon=(k,n=22)=>`<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" class="i-${k}">${glyphs[k]||''}</svg>`
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const btn=(a,html,cl='',label='',attrs='')=>`<button type="button" class="cursor-interaction ${cl}" data-a="${a}" ${label?'aria-label="'+esc(label)+'"':''} ${attrs}>${html}</button>`
const ib=(a,i,label,cl='',n=21)=>btn(a,icon(i,n),'ic '+cl,label)
const labels={star:'STAR',op:'Оператор',driver:'Водитель'}, roleIcon={star:'Star',op:'Headset',driver:'CarFront'}
const quickReply={star:['Перезвоню','Занят'],op:['Перезвоню','Занят','Пишите в заказ'],driver:['Перезвоню','За рулём','Я на адресе']}
const reason={timeout:'Не ответили',declined:'Отклонён',busy:'Занято',offline:'Не в сети',forbidden:'Звонок запрещён',broken:'Связь оборвалась',failed:'Звонок не прошёл',finished:'Звонок завершён',cancelled:'Вызов отменён'}
const clock=C.clock
const avStyle=i=>`--x:${i%3*50}%;--y:${Math.floor(i/3)*50}%`
function districtText(p){
 const zone=p.district||''
 return /^[A-Za-zА-Яа-я0-9]{1,4}$/.test(zone)?'<span aria-hidden="true" class="districtText">'+esc(zone)+'</span>':''
}
function staffBadge(p,mode){
 const glyph=({driver:'DriverMark',op:'OperatorMark',star:'SeniorMark'})[p.role]
 if(!mode||!glyph)return ''
 return '<span aria-hidden="true" class="staffMark '+mode+' role-'+p.role+'">'+icon(glyph,18)+'</span>'
}
const mark='<span class="brand">AMBAR</span>'
function act(type,value,extra={}){call=C.transition(call,{type,id:call.id,value,...extra})}
function notify(text){
 const n=$('.notice');clearTimeout(noticeTimer);n.textContent=text;n.classList.toggle('up',!!text)
 noticeTimer=setTimeout(()=>n.classList.remove('up'),2400)
}
// Фразы быстрого ответа называет страница (её прежний список); ряд рассчитан на три.
if(Array.isArray(opts.replies))quickReply[['star','op','driver'].includes(opts.role)?opts.role:'star']=opts.replies.map(x=>String(x||'').trim()).filter(Boolean).slice(0,3)

// ── люди ────────────────────────────────────────────────────────────────────
// Местный номер человека — его место в people; ключ движка живёт только в памяти.
const people=[],idOf=new Map()
let order=[]                                   // номера людей ростера в порядке сервера
const ROLE={'AMBAR STAR':'star','старший':'star','оператор':'op','свой оператор':'op','планшет':'op','водитель':'driver','свой водитель':'driver'}
const DEVICE={'телефон':'phone','планшет':'tablet','компьютер':'pc'}
const roleOfKey=key=>{const k=String(key).split(':')[0];return k==='star'?'star':k==='op'||k==='dev'?'op':'driver'}
function personFor(key,name){
 key=String(key)
 let id=idOf.get(key)
 if(id==null){
  id=people.length;idOf.set(key,id)
  people.push({id,key,name:String(name||'Кто-то из команды'),role:roleOfKey(key),raw:'',group:'',district:'',pic:-1,device:'',devs:[],tg:false,online:false,pushAvailable:false,allowed:false,tablet:false,mine:false})
 }else if(name&&!people[id].allowed)people[id].name=String(name)
 return people[id]
}
function syncRoster(list){
 for(const p of people){p.allowed=false;p.online=false;p.tg=false;p.group='';p.mine=false;p.devs=[];p.device=''}
 order=[]
 for(const r of Array.isArray(list)?list:[]){
  if(!r||!r.key)continue
  const p=personFor(r.key,r.name)
  p.name=String(r.name||p.name);p.raw=String(r.role||'')
  p.role=ROLE[p.raw]||roleOfKey(r.key);p.tablet=p.raw==='планшет'
  p.mine=p.raw==='свой водитель'||p.raw==='свой оператор'
  p.group=p.raw==='свой водитель'?'mine':p.raw==='свой оператор'?'myop':p.tablet?'tablet':p.role
  p.district=String(r.where||'');p.online=r.online===true;p.tg=r.ring===true
  p.devs=(Array.isArray(r.devs)?r.devs:[]).filter(d=>d in DEVICE)
  p.device=p.tablet?'tablet':DEVICE[p.devs[0]]||''
  p.allowed=true
  if(!order.includes(p.id))order.push(p.id)
 }
}
const GROUPS={
 star:[['AMBAR STAR','star'],['Планшет','tablet'],['Операторы','op'],['Водители','driver']],
 op:[['Ваши водители','mine'],['Старшие','star'],['Планшет','tablet'],['Операторы','op'],['Водители','driver']],
 driver:[['Ваш оператор','myop'],['Старшие','star'],['Операторы','op'],['Водители','driver']]}
// Группа, которой у этой роли нет (планшет у водителя), уходит к своим по роли.
const groupOf=p=>GROUPS[role].some(g=>g[1]===p.group)?p.group:p.role
const roster=()=>GROUPS[role].map(([title,code])=>[title,order.filter(id=>groupOf(people[id])===code)])
const mineIds=()=>order.filter(id=>people[id].group==='mine')
// Показать можно любого известного человека (и того, кто остался только в журнале);
// позвонить — только тому, кто есть в ростере: остальным C.route отвечает «forbidden».
const allowed=id=>!!people[id]
const info=p=>p.tablet?'Общий планшет':(p.role==='star'?'Старший':labels[p.role])+(p.district?' · '+p.district:'')
const via=p=>({offline:'Не в сети',telegram:'Через Telegram',native:'На телефоне',forbidden:'Недоступен',online:'В приложении'+(role==='driver'||!p.devs.length?'':' · '+p.devs.join(', '))})[C.route(p)]
const initial=name=>Array.from(String(name||'').trim())[0]||''
function avatar(p,pres=true,badge=''){
 return `<span class="avatar initial" style="${avStyle(p.pic)}">${p.tablet?icon('Tablet'):esc(initial(p.name))}${staffBadge(p,badge)}${pres?`<i class="${C.route(p)}"></i>`:''}</span>`
}
// Блок «Ваш оператор» у водителя: первый в ростере со словом сервера «свой оператор».
function ownOperator(){
 const p=people[order.find(id=>people[id].group==='myop')]
 if(!p)return ''
 return '<div class="priority">'+btn('profile:'+p.id,avatar(p)+'<span><small>'+esc('Ваш оператор'+(p.district?' · '+p.district:''))+'</small><strong>'+esc(p.name)+'</strong></span>','priorityPeer','Профиль · '+p.name)+ib('dial:'+p.id,'Phone','Позвонить · '+p.name,'priorityDial',21)+'</div>'
}

// ── состояние вида ──────────────────────────────────────────────────────────
// entry — «телефон закрыт»: под видом страница приложения, поверх неё видны только
// свёрнутый звонок и сам экран вызова.
let platform='tg',tablet=0,role=['star','op','driver'].includes(opts.role)?opts.role:'star',call=C.blank(),scene='',panel='',profile=null,tab='recent',onlyMiss=false,query='',problem='load',perm='',entry=true,shift=true,seq=0,rows=[],favorites=[],quick=null,selection=-1,showAudio=false,endState=null,flashText='',camPending=false,errCam=false,lockscreen=false,requestShown=false,headset=false,routeName='Телефон',corner='tr',pipCorner='br',scale=1,nowCall=0,labUse=false,routeTimer,holdTimer,noticeTimer,linkTimer,ackTimer,autoTimer,cameraTimer,answerTimer,quietUntil=0,scroll={list:0,tab:0},noMotion=false
const markScene=()=>{}
// Сфера входящего дышит в такт настоящей трели движка: два сигнала по 0,34 с
// (в 0 и в 0,54 с), раз в три секунды. Своего звука у вида нет.
const RING={id:'ring',ms:880,name:''}
const shapes={ring:[92,90,86,82,78,74,70,66,62,58,24,12,8,6,5,4,92,90,86,82,78,74,70,66,62,58]}
const activeTone=()=>RING
let ringStart=0

// Что движок сообщил о звонке. Экран показывает только это.
const E={ready:false,cam:false,facing:'user',rcam:false,rvideo:false,rmic:true,camOk:false,camKnown:false,canGrant:false,gave:false,quality:'',rejoin:false,safe:null,muted:false}
// Что о моей камере было сказано в прошлый раз (null — в этом звонке ещё не говорили). Отдельно
// от E.camOk: тот на каждом шаге сверяется с движком, а движок гасит камеру и снимает разрешение
// раньше, чем сообщает об этом, — к приходу слова «выключили» прежнего состояния там уже нет.
let camSaid=null
function resetFacts(){camSaid=null;E.cam=false;E.facing='user';E.rcam=false;E.rvideo=false;E.rmic=true;E.camOk=false;E.camKnown=false;E.canGrant=false;E.gave=false;E.quality='';E.rejoin=false;E.safe=null;E.muted=false}

// ── память устройства: прежние ключи, прежний смысл ─────────────────────────
const LS={fav:'ambar_call_fav',quick:'ambar_call_quick',seen:'ambar_call_seen'}
const lsGet=k=>{try{return localStorage.getItem(k)||''}catch(e){return ''}}
const lsSet=(k,v)=>{try{if(v)localStorage.setItem(k,v);else localStorage.removeItem(k)}catch(e){}}
let seenAt=lsGet(LS.seen)
const rowById=new Map()
const stamp=s=>Date.parse(s)||0
// «Прочитано» — отметка времени, как и раньше: пропущенный новее отметки считается новым.
const seen={
 has(id){const r=rowById.get(id);return !r||(!!seenAt&&stamp(r.at)<=stamp(seenAt))},
 add(id){const r=rowById.get(id);if(r&&(!seenAt||stamp(r.at)>stamp(seenAt))){seenAt=r.at;lsSet(LS.seen,seenAt);badgeSoon()}},
 clear(){}}
let favKeys=[],quickKey='',marksOn=false
function loadMarks(){
 if(role!=='star'){favorites=[];quick=null;return}
 try{const a=JSON.parse(lsGet(LS.fav)||'[]');favKeys=Array.isArray(a)?a.map(String):[]}catch(e){favKeys=[]}
 quickKey=lsGet(LS.quick)
 const inRoster=k=>{const id=idOf.get(k);return id!=null&&people[id].allowed?id:null}
 favorites=favKeys.map(inRoster).filter(id=>id!=null)
 quick=quickKey?inRoster(quickKey):null
 marksOn=true
}
// Избранное и быстрый вызов правит вид пакета (favorites, quick); сюда — запись на устройство.
// Ключи людей, которых сейчас нет в ростере, остаются как были.
function saveMarks(){
 if(role!=='star'||!marksOn||!E.ready)return
 const now=favorites.map(id=>people[id]&&people[id].key).filter(Boolean)
 const away=favKeys.filter(k=>{const id=idOf.get(k);return id==null||!people[id].allowed})
 const next=[...now,...away.filter(k=>!now.includes(k))]
 if(JSON.stringify(next)!==JSON.stringify(favKeys)){favKeys=next;lsSet(LS.fav,JSON.stringify(favKeys))}
 const qPerson=quick!=null?people[quick]:null,qAway=quickKey&&(idOf.get(quickKey)==null||!people[idOf.get(quickKey)].allowed)
 const q=qPerson?qPerson.key:qAway?quickKey:''
 if(q!==quickKey){quickKey=q;lsSet(LS.quick,quickKey)}
}
function remember(){saveMarks();badgeSoon()}
let badgeWait=false,badgeLast=-1
function badgeSoon(){
 if(badgeWait)return
 badgeWait=true
 queueMicrotask(()=>{badgeWait=false;const n=C.unread(rows,seen).length
  if(n!==badgeLast){badgeLast=n;try{hooks.badge&&hooks.badge(n)}catch(e){}}})
}

// ── журнал ──────────────────────────────────────────────────────────────────
const MONTHS=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря']
function dayLabel(ms){
 if(!ms)return ''
 const d=new Date(ms),t=new Date()
 const n=Math.round((new Date(t.getFullYear(),t.getMonth(),t.getDate())-new Date(d.getFullYear(),d.getMonth(),d.getDate()))/864e5)
 return n===0?'Сегодня':n===1?'Вчера':d.getDate()+' '+MONTHS[d.getMonth()]
}
const two=n=>String(n).padStart(2,'0')
function syncRecent(list){
 rows=[];rowById.clear()
 for(const r of Array.isArray(list)?list:[]){
  if(!r||!r.key)continue
  const p=personFor(r.key,r.who),at=String(r.at||''),ms=stamp(at),talk=Math.max(0,Math.round(Number(r.talk)||0)),out=String(r.outcome||'')
  const result=talk>0?'answered':out==='no_answer'?'timeout':out==='rejected'?'declined':out==='cancelled'||out==='hangup'?'cancelled':out==='link'?'broken':'failed'
  const d=new Date(ms)
  const row={id:at+'|'+p.id+'|'+r.dir,at,seq:ms,key:p.id,dir:r.dir==='out'?'out':'in',result,duration:talk,time:ms?two(d.getHours())+':'+two(d.getMinutes()):'',day:dayLabel(ms),kind:'audio',video:r.video===true,sid:String(r.sid||'')}
  if(rowById.has(row.id))continue
  rowById.set(row.id,row);rows.push(row)
 }
}

// ── вибрация: одна точка страницы, один отклик на касание ───────────────────
const HAP={selection:1,light:2,medium:3,success:4,warning:5,error:6}
let hapKind='',hapWait=false
function haptic(type='selection'){
 if((HAP[type]||0)>(HAP[hapKind]||0))hapKind=type
 if(hapWait)return
 hapWait=true
 queueMicrotask(()=>{hapWait=false;const k=hapKind;hapKind='';try{hooks.haptic&&hooks.haptic(k)}catch(e){}})
}

// ── настоящие кадры камеры ──────────────────────────────────────────────────
// Два элемента на весь сеанс. Отрисовка звонка заново собирает разметку, а кадры
// переезжают в новые места целыми: дорожки и воспроизведение анимации переживают.
const park=$('.vpark')
function mkVideo(){
 const v=document.createElement('video')
 v.muted=true;v.autoplay=true;v.playsInline=true;v.disablePictureInPicture=true
 v.setAttribute('muted','');v.setAttribute('playsinline','');v.setAttribute('autoplay','')
 return v
}
const vLocal=mkVideo(),vPeer=mkVideo()
park.append(vLocal,vPeer)
function place(v,slot){
 if(v.parentNode===slot)return
 if(slot.moveBefore&&v.isConnected&&slot.isConnected){try{slot.moveBefore(v,null)}catch(e){slot.appendChild(v)}}
 else slot.appendChild(v)
 if(v.srcObject&&v.paused)v.play().catch(()=>{})
}
function parkStreams(){place(vLocal,park);place(vPeer,park)}
function mountStreams(){
 for(const [kind,v] of [['local',vLocal],['peer',vPeer]]){
  const slot=root.querySelector('.stream[data-camera="'+kind+'"] .vslot')
  place(v,slot||park)
 }
}
function setStream(v,stream){
 if(v.srcObject===stream)return
 try{v.srcObject=stream||null}catch(e){}
 if(stream)v.play().catch(()=>{})
}
function cameraPhoto(local,small=false){
 const rear=local&&call.back
 return `<div data-camera="${local?'local':'peer'}" class="stream ${rear?'localRear rear':'front'}${small?' inset':''}"><div class="vslot"></div>${local&&small&&call.cam&&call.link!=='lost'?'<span class="camDot" role="img" aria-label="Ваша камера включена"></span>':''}</div>`
}

// ── уровни голоса — из соединения, а не из синуса ───────────────────────────
// Опрос идёт только пока рисуется сфера; данных нет — волна спокойная.
const lv={me:0,peer:0,at:0,busy:false}
const loud=v=>Number.isFinite(v)&&v>0?Math.min(1,Math.sqrt(v)*1.35):0
function voiceLevels(talking){
 if(!talking){lv.me=lv.peer=0;return [0,0]}
 const now=performance.now(),CALL=engine()
 if(!lv.busy&&now-lv.at>=125&&CALL&&CALL.levels){
  lv.busy=true;lv.at=now
  let wait
  try{wait=CALL.levels()}catch(e){wait=null}
  Promise.resolve(wait).then(x=>{lv.busy=false;if(x){lv.me=loud(x.me);lv.peer=loud(x.peer)}},()=>{lv.busy=false})
 }
 return C.levels(call,lv.me,lv.peer)
}

// ── микрофон и камера: слова и галочки листа доступа ────────────────────────
const micHave=()=>{const c=engine();return !!(c&&c.micGranted&&c.micGranted())}
const camHave=()=>{const c=engine();return !!(c&&c.camGranted&&c.camGranted())}
const micWord=()=>micHave()?'Разрешён':perm==='denied'?'В настройках':'Разрешить'
const camWord=()=>camHave()?'Разрешена':'При включении'
function permSync(){
 if(perm==='denied'&&!micHave())return
 perm=E.ready&&!micHave()?'permissions':''
}

// ── микрофон и вспышка: через прежние действия страницы ─────────────────────
function engineMute(on){
 let r=on
 try{if(hooks.mute)r=hooks.mute(!!on)}catch(e){}
 E.muted=!!r
 return E.muted
}
let torchOn=false,torchStep=0,torchSaid=0
const noTorch=()=>{if(performance.now()-torchSaid>1500){torchSaid=performance.now();notify('На этой камере вспышки нет')}torchOff();return 0}
function torchOff(){
 if(!torchOn)return
 torchOn=false;torchStep=0
 try{Promise.resolve(hooks.torch&&hooks.torch(false)).catch(()=>{})}catch(e){}
}
function engineTorch(level){
 const CALL=engine(),want=level>0
 if(want&&!(CALL&&CALL.torchOk&&CALL.torchOk()))return noTorch()
 if(NATIVE){
  // Яркость вспышки в приложении плавная: шлём каждый новый процент, но не каждое движение пальца.
  const step=Math.round(level)
  if(step!==torchStep&&CALL)CALL.torchLevel(step/100)
  torchOn=want;torchStep=step
  return step
 }
 let track=null
 try{track=CALL&&CALL.torchTrack?CALL.torchTrack():null}catch(e){}
 const dim=!!(window.AmbarTorch&&track&&AmbarTorch.dimmable(track))
 if(want!==torchOn){
  torchOn=want;if(!want)torchStep=0
  let run
  try{run=hooks.torch&&hooks.torch(want)}catch(e){run=Promise.reject(e)}
  Promise.resolve(run).catch(()=>{
   if(!want)return
   torchOn=false;torchStep=0
   if(call.id&&call.torch){call={...call,torch:false,torchLevel:0};renderCall()}
  })
 }
 if(want&&dim){
  // Ступени — общие со сканером (vendor/ambar-torch.js); без них свет только «горит / не горит».
  const step=Math.max(1,Math.min(AmbarTorch.STEPS,Math.round(level/100*AmbarTorch.STEPS)))
  if(step!==torchStep){torchStep=step;try{AmbarTorch.set(step,{track:()=>{const c=engine();return c&&c.torchTrack?c.torchTrack():null},hap:()=>{}})}catch(e){}}
 }
 return want?(dim?level:100):0
}

// ── куда идёт голос ─────────────────────────────────────────────────────────
// Список есть только в приложении на айфоне. В телеграме и в браузере звук ведёт сама система: выбирать
// не из чего, и кнопки нет. Ключи — как в пакете: «Телефон» (у уха), «Динамик»; наушники и машина — d0, d1…
let outputs=[]
const outNow=()=>outputs.find(o=>o.key===routeName)||outputs[0]
const outIcon=o=>!o||o.kind==='receiver'?'Earpiece':o.kind==='speaker'?'Volume2':o.kind==='car'?'CarFront':/pods/i.test(o.name)?'Pods':'Headphones'
const routeI=()=>{const o=outNow();return !o||o.kind==='receiver'?'Volume2':o.kind==='speaker'?'Loudspeaker':outIcon(o)}
const routeChoices=()=>outputs.map(o=>[o.key,o.kind==='receiver'?'iPhone':o.kind==='speaker'?'Динамик':o.name,outIcon(o)])
function routeButtonLabel(){
 const o=outNow()
 return headset?'Выбрать устройство · '+(!o||o.kind==='receiver'?'iPhone':o.kind==='speaker'?'Динамик':o.name):routeName==='Телефон'?'Включить громкую связь':'Выключить громкую связь'
}
function syncRoute(r){
 let n=0
 const was=outputs.map(o=>o.id).join('|'),old=routeName
 outputs=(r&&Array.isArray(r.list)?r.list:[]).filter(x=>x&&x.id).slice(0,4).map(x=>{
  const kind=String(x.kind||'')
  return {id:String(x.id),kind,name:String(x.name||'Наушники'),key:kind==='receiver'?'Телефон':kind==='speaker'?'Динамик':'d'+n++}
 })
 if(outputs.length<2)outputs=[]
 headset=outputs.some(o=>o.kind!=='receiver'&&o.kind!=='speaker')
 const o=outputs.find(o=>o.id===String(r&&r.id||''))
 routeName=o?o.key:'Телефон'
 if(!call.id||call.mini||call.phase==='ring')return
 if(was!==outputs.map(o=>o.id).join('|')||!$('.deck [data-a=route]'))renderCall()
 else if(old!==routeName){updateOutputButton();if($('.deck.routing'))collapseOutputs();else glideControl('route')}
}
function engineRoute(key){
 const c=engine(),o=outputs.find(o=>o.key===key)
 if(!o||!c||!c.setRoute)return
 routeName=key
 c.setRoute(o.id)
}

// ── кадры в приложении ──────────────────────────────────────────────────────
// Приложение кладёт их под страницу ровно туда, где в браузере стоит <video>. Пока видео на экране, места
// сверяются каждый кадр: окошко возят пальцем, экран складывают, панель раскрывают — картинка идёт следом.
let paneRaf=0,paneWas='',shadeWas=null
const px=v=>Math.round(v*10)/10
function paneOf(kind){
 const el=root.querySelector('.stream[data-camera="'+kind+'"]')
 if(!el||!(kind==='local'?call.cam:call.remote))return null
 const r=el.getBoundingClientRect()
 if(r.width<2||r.height<2)return null
 const edge=el.closest('.floatpip,.tinyvideo'),css=getComputedStyle(edge||el).borderTopLeftRadius,k=el.offsetWidth?r.width/el.offsetWidth:1
 const out={x:px(r.left),y:px(r.top),w:px(r.width),h:px(r.height),r:px(/%/.test(css)?Math.min(r.width,r.height)*parseFloat(css)/100:(parseFloat(css)||0)*k)}
 // Свёрнутый звонок — окошко над страницей: под ней его не было бы видно.
 if(edge&&edge.matches('.tinyvideo'))out.over=true
 if(kind==='local')out.mirror=!call.back
 return out
}
function paneSync(){
 if(!NATIVE)return
 cancelAnimationFrame(paneRaf)
 const on=videoOn(),wide=on&&!call.mini
 const peer=on?paneOf('peer'):null,local=on?paneOf('local'):null
 const next={peer,local,top:peer&&local&&peer.w*peer.h<local.w*local.h?'peer':'local'},key=JSON.stringify(next)
 const shade=box.querySelector('.shade'),moved=key!==paneWas
 if(moved||shade!==shadeWas){
  shadeWas=shade
  // Тень у края кадра рисует страница, и на окошке второй камеры ей не место: вырезаем его из тени.
  const small=wide&&peer&&local?next[next.top]:null
  if(shade){
   const at=shade.getBoundingClientRect(),r=small&&small.r,arc=small&&'a'+r+' '+r+' 0 0 1 '
   shade.style.clipPath=!small?'':'path(evenodd,"M0 0H'+px(at.width)+'V'+px(at.height)+'H0ZM'+px(small.x-at.left+r)+' '+px(small.y-at.top)
    +'h'+px(small.w-2*r)+arc+r+' '+r+'v'+px(small.h-2*r)+arc+-r+' '+r+'h'+px(2*r-small.w)+arc+-r+' '+-r+'v'+px(2*r-small.h)+arc+r+' '+-r+'Z")'
  }
 }
 if(moved){
  paneWas=key
  const c=engine()
  if(c&&c.layout)c.layout(next)
 }
 root.classList.toggle('clear',wide)
 document.documentElement.classList.toggle('ambar-video',wide)
 if(on)paneRaf=requestAnimationFrame(paneSync)
}
if(NATIVE&&!document.getElementById('ambarVideoCss')){
 const st=document.createElement('style')
 st.id='ambarVideoCss'
 st.textContent='html.ambar-video,html.ambar-video body{background:none!important}'
  +'html.ambar-video body>:not(#ambarCalls){visibility:hidden!important;opacity:0!important;transition:none!important}'
  +'html.ambar-video::before,html.ambar-video::after,html.ambar-video body::before,html.ambar-video body::after{display:none!important}'
 document.head.appendChild(st)
}

;

// The list stays mounted until the user actually switches lists. Only the contact
// page slides. No list measurements, image resampling or per-frame layout loop.
let originEl=null,profileRun=0,profileMotion=[],profileClosing=false
let viewGroup=0,mayGoBack=false
const canNavigate=()=>false
const currentRoute=()=>call.id&&call.mini?(videoOn()?'pip':live()?'mini':'dialMini'):labUse||query?'search':tab==='contacts'?'contacts':onlyMiss?'missed':'list'
const starLabel=id=>favorites.includes(id)?'Убрать из избранного':'В избранное'
function contactLog(id){
 const records=C.history(problem==='empty'?[]:rows).src.filter(r=>r.key===id&&!(problem==='nomiss'&&C.missed(r))).slice(0,10)
 if(!records.length)return '<p class="logEmpty">С этим контактом ещё не было звонков</p>'
 return '<ol class="callLog">'+records.map(r=>{
  const missed=C.missed(r),answered=r.result==='answered'||r.duration>0
  const label=answered?(r.dir==='in'?'Входящий':'Исходящий'):r.result==='timeout'?(r.dir==='in'?'Пропущенный':'Нет ответа'):reason[r.result]||'Вызов'
  const glyph=missed?'PhoneMissed':r.kind==='video'?'Video':r.dir==='in'?'ArrowDownLeft':'ArrowUpRight'
  const meta=[r.day,r.kind==='video'?'Видео':'',r.duration?clock(r.duration):''].filter(Boolean).join(' · ')
  return '<li class="'+(missed?'unanswered':'')+'"><i>'+icon(glyph,19)+'</i><span><b>'+esc(label)+'</b><small>'+esc(meta)+'</small></span><time>'+esc(r.time)+'</time></li>'
 }).join('')+'</ol>'
}
function contactButtons(p){
 if(call.id)return btn('resume',icon('PhoneCall',24),'contactPrimary resumeActive','Вернуться к звонку · '+call.peer.name)
 const noSignal=['offline','forbidden'].includes(C.route(p))
 const dial=btn('dial:'+p.id,icon('Phone',25),'contactPrimary',(noSignal?'Нет связи · ':'Позвонить · ')+p.name,noSignal?'disabled':'')
 const video=C.canVideo(role,p)&&!noSignal?btn('video:'+p.id,icon('Video',25),'contactVideo','Видео · '+p.name):''
 return video+dial
}
function profileHtml(id){
 const p=people[id],fav=favorites.includes(id),route=C.route(p),isStar=role==='star'
 const title=p.tablet?'Общий планшет':p.role==='star'?'Старший':labels[p.role]
 const extra=p.district?' · '+p.district:''
 const online=({online:'В сети',native:'Доступен',telegram:'Через Telegram',offline:'Не в сети',forbidden:'Недоступен'})[route]
 const star=isStar?btn('star:'+id,icon('Star',21),'contactKey contactSave',starLabel(id),'aria-pressed="'+fav+'"'):''
 const shortcut=isStar?btn('pin:'+id,icon('Zap',19)+'Быстрый вызов<i aria-hidden="true"></i>','contactPin','Быстрый вызов · '+p.name,'role="switch" aria-checked="'+(quick===id)+'"'):''
 return '<article style="'+ambience(p)+'" class="personpage '+(p.pic>=0?'picture':'monogram')+'" aria-label="Профиль · '+esc(p.name)+'">'+
 '<header class="contactTop">'+(tablet?'<span></span>':ib('back','ChevronLeft','Назад к списку','contactKey',24))+'<span></span>'+star+'</header>'+
 '<div class="contactBody"><section class="contactHero"><div class="contactScene"><div class="contactPortrait">'+avatar(p,false,'large')+'</div><div class="contactFocus"><div class="contactWords">'+
 '<h2>'+esc(p.name)+'</h2><p class="contactCaption"><span>'+esc(title+extra)+'</span><span class="presence '+route+'">'+online+'</span></p></div>'+
 '<div class="contactButtons">'+contactButtons(p)+'</div></div></div>'+shortcut+'</section>'+
 '<section class="contactTimeline"><h3>История звонков</h3>'+contactLog(id)+'</section></div></article>'
}
function profileSection(id){
 return '<section class="detail" data-contact="'+id+'" aria-label="Профиль" tabindex="-1">'+(people[id]?profileHtml(id):'')+'</section>'
}
function syncContact(){
 const page=$('.detail')
 if(!page)return
 const p=people[Number(page.dataset.contact)]
 const buttons=p&&page.querySelector('.contactButtons')
 if(buttons)buttons.innerHTML=contactButtons(p)
}
function stopPageAnimations(){
 profileRun++
 for(const a of profileMotion)a?.cancel()
 profileMotion=[]
}
function resetProfileNav(){
 stopPageAnimations()
 profileClosing=false;originEl=null;viewGroup++;mayGoBack=false
}
function updatePins(){
 if(!$('.rail'))return
 const row=$('.favrow'),left=row?.scrollLeft||0,top=row?.scrollTop||0
 if(row&&role==='star'){
  const wrap=$('.pins')
  wrap.outerHTML=priority()
  const fresh=$('.favrow')
  if(fresh){fresh.scrollLeft=left;fresh.scrollTop=top;if(query)$('.pins').hidden=true}
 }
}
function toggleMark(id,type,el){
 if(role!=='star'||!allowed(id)||!(profile===id||tablet&&selection===id))return
 if(type==='star'){
   const had=favorites.includes(id)
   favorites=had?favorites.filter(x=>x!==id):[...favorites,id]
   el.setAttribute('aria-pressed',String(!had))
   el.setAttribute('aria-label',starLabel(id))
   animate(el.querySelector('svg'),[{transform:'scale(.64)'},{transform:'scale(1.13)',offset:.64},{transform:'none'}],230)
 }else{
   quick=quick===id?null:id
   el.setAttribute('aria-checked',String(quick===id))
   animate(el.querySelector('svg'),[{transform:'scale(.72)'},{transform:'scale(1.13)',offset:.63},{transform:'none'}],230)
 }
 updatePins()
}
function mountProfile(id,el,fromBrowser=false){
 if(!allowed(id)||!people[id]||profileClosing||profile!==null||call.id&&!call.mini)return
 if(panel)openPanel('')
 if(tablet){selection=id;renderBase();return}
 const rail=$('.rail')
 if(!rail)return
 if(shadow.activeElement?.matches('input'))shadow.activeElement.blur()
 notify('');originEl=el;profile=id
 clearTimeout(ackTimer)
 rail.inert=true
 bg.insertAdjacentHTML('beforeend',profileSection(id))
 const page=$('.detail')
 if(!call.id)markScene('profile')
 if(canNavigate()&&!fromBrowser){
   try{
    history.pushState({ambarContact:id,group:viewGroup,role},'')
    mayGoBack=true
   }catch{}
 }
 if(fromBrowser)mayGoBack=true
 stopPageAnimations()
 const seq=profileRun
 const done=()=>{if(seq!==profileRun||!page.isConnected)return
   rail.classList.add('underContact');profileMotion=[]
 }
 if(!reduce.matches){
  const turn=animate(page,[{transform:'translate3d(100%,0,0)'},{transform:'translate3d(0,0,0)'}],315,'cubic-bezier(.22,.74,.19,1)')
  profileMotion=[turn,animate(rail,[{transform:'none',opacity:1},{transform:'translate3d(-17%,0,0)',opacity:.46}],315),
   animate(page.querySelector('.contactFocus'),[{transform:'translateY(9px)',opacity:.25},{transform:'none',opacity:1}],330)]
  if(turn)turn.finished.then(done,()=>{});else done()
 }else done()
 page.focus({preventScroll:true})
}
function slideContact(g,dx){
 if(!g.el?.isConnected||profileClosing||reduce.matches)return
 const x=Math.max(0,Math.min(1,dx/g.width))
 if(!g.drag&&x<.02)return
 if(!g.drag){g.drag=true;stopPageAnimations();g.rail.classList.remove('underContact')}
 g.xNow=x
 g.el.style.transform='translate3d('+x*100+'%,0,0)'
 g.rail.style.transform='translate3d('+(-17*(1-x))+'%,0,0)'
 g.rail.style.opacity=String(.46+.54*x)
}
function finishContactSwipe(g,dx,dy,cancel){
 if(!g.el?.isConnected||profileClosing||profile===null)return
 const complete=!cancel&&dx>Math.abs(dy)*1.25&&(dx>g.width*.31||dx>54&&performance.now()-g.began<280)
 if(complete){leaveProfile(false,g.xNow||0);return}
 if(!g.drag)return
 const rail=g.rail,from=g.xNow||0
 const seq=profileRun
 const end=()=>{if(seq===profileRun){rail.classList.add('underContact');profileMotion=[]}}
 const a=animate(g.el,[{transform:g.el.style.transform},{transform:'none'}],175)
 const b=animate(rail,[{transform:rail.style.transform,opacity:.46+.54*from},{transform:'translate3d(-17%,0,0)',opacity:.46}],175)
 g.el.style.transform='';rail.style.transform='';rail.style.opacity=''
 profileMotion=[a,b];if(a)a.finished.then(end,()=>{});else end()
}
function leaveProfile(pop=false,from=0){
 if(profile===null||profileClosing)return
 const id=profile,page=$('.detail'),rail=$('.rail')
 if(!page||!rail)return
 profileClosing=true
 if(!pop&&mayGoBack&&canNavigate()&&history.state?.ambarContact===id&&history.state.group===viewGroup){
  try{history.back()}catch{}
 }
 mayGoBack=false
 const origin=originEl
 originEl=null
 const liveTransform=profileMotion.length&&!from?getComputedStyle(page).transform:'none'
 stopPageAnimations()
 const seq=profileRun
 page.inert=true
 rail.classList.remove('underContact')
 const complete=()=>{
  if(seq!==profileRun)return
  page.remove();rail.style.transform='';rail.style.opacity='';rail.inert=false
  profileClosing=false;profile=null;profileMotion=[]
  if(!call.id&&!endState)markScene(currentRoute())
  if(!bg.inert&&!pop&&origin?.isConnected)origin.focus({preventScroll:true})
  markRead()
 }
 const ms=Math.round(265-145*from)
 const a=animate(page,[{transform:liveTransform!=='none'?liveTransform:'translate3d('+from*100+'%,0,0)'},{transform:'translate3d(100%,0,0)'}],ms,'cubic-bezier(.28,.65,.38,1)')
 if(!a){complete();return}
 profileMotion=[a,animate(rail,[{transform:'translate3d('+(-17*(1-from))+'%,0,0)',opacity:.46+.54*from},{transform:'none',opacity:1}],ms,'cubic-bezier(.28,.65,.38,1)')]
 a.finished.then(complete,complete)
}
if(canNavigate())window.addEventListener('popstate',e=>{
 const state=e.state
 if(profileClosing)return
 if(profile!==null){leaveProfile(true);return}
 if(state?.group===viewGroup&&role===state.role&&Number.isInteger(state.ambarContact))mountProfile(state.ambarContact,null,true)
})


;

const findMatch=p=>(p.name+' '+p.district+' '+info(p)).toLocaleLowerCase('ru').includes(query.trim().toLocaleLowerCase('ru'))
function tile(p){
 const person=btn('profile:'+p.id,avatar(p)+'<span>'+esc(p.name.split(' ')[0])+'</span>','person','Профиль · '+p.name)
 return role==='star'&&quick===p.id?'<div class="speedContact">'+person+btn('dial:'+p.id,icon('Zap',12),'speedDial','Быстрый вызов · '+p.name)+'</div>':person
}
function listRow(p,r=null,sheet=''){
 const sample=!!sheet&&sheet!=='dial',hint=r?(r.miss?(r.result==='declined'?'Отклонён':'Пропущен'):r.result==='cancelled'?'Отменён':r.duration?clock(r.duration):reason[r.result]||'Вызов'):via(p)
 const name=`<strong>${esc(p.name)}</strong>${r?.n>1?`<b>×${r.n}</b>`:''}`+(role==='driver'&&!r&&p.district?`<small>${esc(p.district)}</small>`:'')
 const historyText=r?icon(r.kind==='video'?'Video':r.dir==='in'?'ArrowDownLeft':'ArrowUpRight',15)+hint:''
 if(!sheet){
   const desc=r?(r.duration?(r.kind==='video'?'Видео':r.dir==='in'?'Входящий':'Исходящий')+' · '+hint:hint):via(p)
   const badge=r?icon(r.miss?(r.result==='declined'?'EndCall':'PhoneMissed'):r.kind==='video'?'Video':r.dir==='in'?'ArrowDownLeft':'ArrowUpRight',15):''
   const who=`<span class="who"><span>${name}</span><small>${badge}${desc}</small></span>`
   const body=avatar(p,!r)+who+(r?`<time>${r.time}</time>`:'')
   const callBtn=ib('dial:'+p.id,'Phone','Позвонить · '+p.name,'callNow '+(C.route(p)==='offline'?'unavailable':''),19)
   return `<div class="row journal ${r?'islog':''} ${r?.miss?'miss':''} ${tablet&&selection===p.id?'focusrow':''}" data-peer="${p.id}">
    <div class="rowmain">${btn('profile:'+p.id,body+'<span class="peekArrow">'+icon('ChevronRight',17)+'</span>','personrow','Профиль · '+p.name+' · '+desc+(r?' · '+r.time:''))}${callBtn}</div>
    </div>`
 }
 const action=sheet==='dial'?'profile':sheet
 return `<div class="row ${r?'islog':''} ${r?.miss?'miss':''} ${tablet&&selection===p.id?'focusrow':''}" data-peer="${p.id}">
 ${btn(action+':'+p.id,avatar(p)+`<span class="who"><span>${name}</span><small>${r?historyText:via(p)}</small></span>`+(r?`<time>${r.time}</time>`:''),'personrow')}
 ${sample?ib(sheet+':'+p.id,(sheet==='favpick'?favorites.includes(p.id):quick===p.id)?'Check':'Circle','Выбрать '+p.name,'check '+((sheet==='favpick'?favorites.includes(p.id):quick===p.id)?'chosen':'')):((sheet!=='dial'&&C.canVideo(role,p)&&C.route(p)!=='offline'?ib('video:'+p.id,'Video','Видео · '+p.name,'vbtn',19):'')+ib('dial:'+p.id,'Phone','Позвонить · '+p.name,'tel '+(C.route(p)==='offline'?'unavailable':''),19))}
 </div>`
}
function blank(i,t,cta=''){return `<div class="empty"><span>${icon(i,32)}</span><strong>${t}</strong>${cta}</div>`}
function groupList(sheet=''){
 let html=''
 for(let [title,ids] of roster()){
 const list=ids.map(i=>people[i]).filter(p=>sheet||findMatch(p))
 if(list.length)html+=`<h3>${title}</h3>`+list.map(p=>listRow(p,null,sheet)).join('')
 else if(title==='Ваши водители'&&!sheet&&!query)html+='<h3>Сейчас нет своих водителей</h3>'
 }
 return html||blank('Search','Ничего не найдено')
}
function historyData(){
 return C.history(problem==='empty'?[]:rows,r=>allowed(r.key)&&findMatch(people[r.key])&&!(problem==='nomiss'&&C.missed(r)))
}
function showList(){
 const matches=historyData()
 let html='',day=''
 if(problem==='pick')html=blank('Headset','Сначала выберите оператора')
 else if(['error','outage'].includes(problem))html=blank(problem==='error'?'RefreshCw':'WifiOff',problem==='error'?'Не удалось загрузить список':'Нет соединения',btn('reload','Повторить','fill'))
 else if(problem==='load')html='<div class="skel"></div>'.repeat(6)
 else if(tab==='contacts')html=groupList()
 else{
 for(let r of matches.groups.filter(x=>!onlyMiss||x.miss)){
 if(day!==r.day){day=r.day;html+='<h3>'+day+'</h3>'}
 html+=listRow(people[r.key],r)
 }
 if(!html)html=query?blank('Search','Ничего не найдено'):onlyMiss?blank('CheckCheck','Пропущенных нет'):blank('History','Звонков ещё не было')
 }
 $('.feed').innerHTML=html
 const n=$('.nmiss')
 if(n)n.textContent=matches.count||''
}
function priority(){
 if(['outage','load','error'].includes(problem)||tab==='contacts'&&role!=='star')return ''
 if(role==='driver')return ownOperator()
 const ids=role==='star'?[...new Set([quick,...favorites].filter(id=>id!=null&&allowed(id)))]:mineIds()
 const edit=''
 return ids.length||role==='star'?`<div class="pins"><div class="favhead"><h3>${role==='op'?'Ваши водители':'Избранные'}</h3>${edit}</div><div class="favrow">${ids.map(i=>tile(people[i])).join('')}${role==='star'&&!ids.length?btn('fav',`<span class="avatar add">${icon('Plus')}</span><span>Добавить</span>`,'person') :''}</div></div>`:''
}
function main(){
 let unread=C.unread(rows,seen).length
 const badge=unread?`<b class="badge">${unread}</b>`:''
 if(entry)return ''
 const head=tab==='recent'?'Звонки':'Контакты'
 return `<div class="rail">
 <div class="title">${ib('home','ChevronLeft','Закрыть','plain',23)}<h1>${head}</h1><div class="toptools">${ib('lookup','Search','Поиск','plain')}${role==='op'?ib('new','Plus','Новый звонок','plain'):''}${ib('more','Ellipsis','Настройки телефона','plain')}</div></div>
 ${perm?btn('permissions',icon('Mic',22)+`<span>${perm==='permissions'?'Микрофон и камера':'Нет доступа к микрофону'}</span>`+icon('ChevronRight',18),'perm'):''}
 <div class="search ${labUse||query?'searchon':''}">${icon('Search',19)}<input type="search" autocomplete="off" placeholder="Имя или район" aria-label="Поиск" value="${esc(query)}">${ib('clear','X','Закрыть поиск','',18)}</div>
 ${priority()}
 ${tab==='recent'?`<div class="segments ${onlyMiss?'right':''}"><i></i>${btn('all','Все',!onlyMiss?'chosen':'')}${btn('missed','Пропущенные <b class="nmiss"></b>',onlyMiss?'chosen':'')}</div>`:''}
 <div class="feed"></div>
 <div class="dock ${tab==='contacts'?'second':''}" role="navigation" aria-label="Телефон"><i class="lens"></i>${btn('recent',icon('History',23)+'<span>Недавние</span>'+badge,tab==='recent'?'chosen':'','Недавние',tab==='recent'?'aria-current="page"':'')}${btn('contacts',icon('UsersRound',23)+'<span>Контакты</span>',tab==='contacts'?'chosen':'','Контакты',tab==='contacts'?'aria-current="page"':'')}</div>
 </div>${tablet?profileSection(selection):profile!==null?profileSection(profile):''}`
}
function markRead(){
 clearTimeout(ackTimer)
 if(endState||entry||profile!==null||tab!=='recent'||problem||query||panel||call.id&&!call.mini||document.hidden)return
 const ids=C.unread(rows,seen).map(r=>r.id)
 if(!ids.length)return
 ackTimer=setTimeout(()=>{
 if(endState||entry||profile!==null||tab!=='recent'||problem||query||panel||call.id&&!call.mini||document.hidden)return
 ids.forEach(id=>seen.add(id));$$('.dock .badge').forEach(n=>n.remove())
 },650)
}
function renderBase(keep=true){
 const pos=keep?$('.feed')?.scrollTop||0:0
 const oldContact=$('.detail')
 const prevY=keep&&oldContact?.dataset.contact===String(profile)?oldContact.scrollTop:0
 const prevX=keep?$('.favrow')?.scrollLeft||0:0
 if(oldContact)stopPageAnimations()
 if(profileClosing){profileClosing=false;profile=null}
 bg.innerHTML=main()
 if(!entry){
  if(query&&$('.pins,.priority'))$('.pins,.priority').hidden=true
  showList();$('.feed').scrollTop=pos
  if(prevX&&$('.favrow'))$('.favrow').scrollLeft=prevX
  if(profile!==null&&!tablet){
   $('.rail').inert=true;$('.rail').classList.add('underContact')
   $('.detail').scrollTop=prevY
  }
 }
 markRead()
}


;

function ringScreen(person){
 const kind=call.requested?'Видеозвонок':'Аудиозвонок'
 const calltype=call.requested?'Video':'Phone'
 const who=`<div class="posterName"><div class="inviteType">${icon(calltype,16)} AMBAR <b>·</b> ${kind}${districtText(person)}</div>${callIdentity(person)}</div>`
 const core=`<div class="portrait"><canvas class="voiceArt" aria-hidden="true"></canvas>${avatar(person,false,'large')}</div>`
 const reject=btnRound('decline','EndCall','Отклонить','red').replace('<button ','<button aria-description="Без сообщения" ')
 const reply=btnRound('reply','MessageCircle','Сообщение','answerText').replace('<button ','<button aria-expanded="false" aria-description="Выберите фразу, чтобы отклонить звонок с ответом" ')
 const slide=`<div class="slider"><div><span>Сдвиньте для ответа</span>${icon('ChevronRight',18)}</div>${btn('slide',icon(calltype,29),'grab','Ответить на звонок')}</div>`
 const answer=`<div class="inways"><i class="replyGlass" aria-hidden="true"></i><div class="answers">${reject}${quickReply[role]?.length?reply:''}</div>${slide}</div>`
 return `<div class="full ring ${lockscreen?'lock':''}" role="group" aria-label="Входящий вызов · ${esc(person.name)}">${who}${core}<div class="bottomcall">${answer}</div></div>`
}
function entrance(){
 const el=$('.full.ring')
 if(!el||reduce.matches)return
 animate(el.querySelector('.portrait'),[{transform:'scale(.92)',opacity:.46},{transform:'none',opacity:1}],540)
 animate(el.querySelector('.posterName'),[{transform:'translateY(-8px)',opacity:0},{transform:'none',opacity:1}],395)
 animate(el.querySelector('.inways'),[{transform:'translateY(16px)',opacity:0},{transform:'none',opacity:1}],420)
}
function awaitConnection(){
 const layer=$('.full.ring')
 if(!layer||reduce.matches)return null
 resonance.join=performance.now()
 const before=layer.querySelector('.avatar').getBoundingClientRect()
 const slide=layer.querySelector('.slider').getBoundingClientRect()
 return ()=>{
   const at=$('.portrait .avatar')?.getBoundingClientRect(), deck=$('.deck')
   if(!at?.width)return
   const x=(before.x+before.width/2-at.x-at.width/2)/scale,y=(before.y+before.height/2-at.y-at.height/2)/scale
   animate($('.portrait'),[{transform:`translate(${x}px,${y}px) scale(${before.width/at.width})`},{transform:'none'}],555,'cubic-bezier(.27,.72,.24,1)')
   animate($('.callingname'),[{transform:'translateY(12px)',opacity:0},{opacity:0,offset:.21},{transform:'none',opacity:1}],480)
   animate($('.callnav'),[{opacity:0},{opacity:1}],380)
   if(deck){
     const frame=deck.getBoundingClientRect()
     const dy=(slide.y-frame.y+(slide.height-frame.height)/2)/scale
     const resize='translateY('+dy+'px) scale('+slide.width/frame.width+','+slide.height/frame.height+')'
     animate(deck,[{transform:resize},{transform:'scale(1.012,1.024)',offset:.75},{transform:'none'}],405)
     const actions=Array.from(deck.querySelectorAll('button'))
     actions.forEach((btn,i)=>{
       const distance=(i-(actions.length-1)/2)*-15
       const delay=(actions.length-1-i)*24
       btn.animate([{opacity:0,transform:'translate('+distance+'px, 6px) scale(.48)'},{opacity:1,transform:'scale(1.045)',offset:.74},{opacity:1,transform:'none'}],{duration:320,delay,fill:'backwards',easing:'cubic-bezier(.19,.8,.21,1)'})
     })
   }
 }
}


;

const btnRound=(a,i,t,state='',sz=26)=>btn(a,`<i>${icon(i,sz)}</i><span>${t}</span>`,'round '+state,t)
const sign=()=>`<span aria-label="${call.link==='ok'?(E.quality?'Хорошая связь':'Связь измеряется'):call.link==='weak'?'Слабая связь':'Связь потеряна'}" class="signal ${call.link}"><i></i><i></i><i></i><i></i></span>`
const live=()=>call.phase==='live'
const videoOn=()=>live()&&(call.cam||call.remote)
const timer=()=>clock((Date.now()-(call.connectedAt??Date.now()))/1000)
const callTime=()=>`<time class="count">${timer()}</time>`
const keyStrip=(large=false)=>call.keys?call.keys.map(x=>large?`<span>${esc(x)}</span>`:`<span class="roller" aria-hidden="true"><b>${esc(x)}</b><em>${esc(x)}</em></span>`).join(''):''
const flipLabel=()=>call.back?'Переключить на фронтальную камеру':'Переключить на основную камеру'
// A lens change keeps both streams mounted. Only the local picture and camera tools change.
const callSignal=()=>call.link==='weak'
 ?'<span class="weakControl">'+sign()+(videoOn()?'':'<span class="weakLabel">Слабая связь</span>')+'</span>'
 :sign()
// A mute tap only changes the local control.
const micLabel=()=>call.muted?'Включить микрофон':'Выключить микрофон'
function micButton(){
 const shapes=icon('Mic',27)+icon('MicOff',27)
 return btn('mute','<i>'+shapes+'</i>','round micControl'+(call.muted?' white':''),micLabel(),'aria-pressed="'+call.muted+'"')
}
function switchMicrophone(){
 const key=box.querySelector('.micControl')
 if(!key||call.mini||!call.id||call.phase==='ring')return
 act('mute',engineMute(!call.muted))
 key.classList.toggle('white',call.muted)
 key.setAttribute('aria-pressed',String(call.muted))
 key.setAttribute('aria-label',micLabel())
 T.play(call.muted?'mute':'unmute')
 // The running meter samples the flags. Only reschedule when entering or leaving silence on both ends.
 if(call.quiet)drawMeter()
}
function ambience(p){
 const lights=[['#916850','#414c65'],['#906043','#5b505e'],['#535e78','#733e38'],['#77604b','#434e56'],['#685265','#834d37'],['#585c77','#605240'],['#8e6243','#3d515e'],['#5d435b','#415f77'],['#5e4f43','#5d4966']]
 const [one,two]=lights[p.pic]||lights[p.id%lights.length]
 return '--toneA:'+one+';--toneB:'+two
}
const status=()=>call.phase==='ring'?(call.requested?'Входящий видеозвонок':'Входящий звонок'):call.phase==='joining'?'Соединение…':call.phase==='dial'?(call.via==='telegram'?'Звоним через Telegram':call.requested?'Видеовызов…':'Звоним…'):call.link==='lost'?'Восстанавливаем связь…':call.link==='weak'?'Слабая связь':''
const hasDriverControl=()=>E.canGrant
function pulseCameraLock(){
 const lock=box.querySelector('.deck .locked .videoPadlock')
 if(!lock||reduce.matches)return
 for(const motion of lock.getAnimations?.()||[])motion.cancel()
 animate(lock,[
  {transform:'none',color:'#b9b6c1'},
  {transform:'translateX(-1px) scale(1.15)',color:'#ffda93',offset:.22},
  {transform:'translateX(.8px) scale(1.12)',color:'#ffda93',offset:.43},
  {transform:'translateX(-.35px) scale(1.04)',color:'#f9dab0',offset:.67},
  {transform:'none',color:'#b9b6c1'}
 ],300,'ease-out')
}
function audioControls(){
 const action=(a,i,t,state='',checked=false)=>btn(a,`<i>${icon(i,27)}${a==='cam'&&call.cam&&(!call.remote||call.swap)?'<span class="camDot" role="img" aria-label="Передаётся видео"></span>':''}</i>`,'round '+state,t,`aria-pressed="${checked}"`)
 const mic=micButton()
 const camera=action('cam',!call.grant?'VideoLock':call.cam?'Video':'VideoOff',!call.grant?(call.peer.role==='op'?'Камера заблокирована, требуется разрешение оператора':'Камера недоступна, только аудиосвязь'):call.cam?'Выключить камеру':'Включить камеру',call.cam?'active':!call.grant?'locked':'',call.cam)
 const route=!outputs.length||tablet&&!headset?'':action('route',routeI(),routeButtonLabel(),routeName==='Телефон'?'':'active',routeName!=='Телефон')
 const end=btnRound('end','EndCall',live()?'Завершить':'Отменить','red')
 const opening=call.phase==='joining'&&call.dir==='in'
 const controls=[mic,live()?camera:opening?camera.replace('<button ','<button disabled '):'',route,end].filter(Boolean)
 return `<div class="deck n${controls.length}"><div class="deckGlass" aria-hidden="true"></div>${controls.join('')}</div>`
}
function callIdentity(p){
 const accessible=esc(p.name+' · '+info(p))
 return `<h2 class="contactLine${p.name.length>13?' longName':''}" aria-label="${accessible}"><span>${esc(p.name)}</span></h2>`
}
function callHTML(){
 if(call.phase==='ring')return ringScreen(call.peer)
 let p=call.peer, v=videoOn(),both=call.cam&&call.remote,local=call.cam&&(!call.remote||call.swap)
 const distant=call.quiet?'<span class="peerSilence" role="img" aria-label="Собеседник отключил микрофон">'+icon('MicOff',16)+'</span>':''
 const infoTop=live()?btn('keys',(call.keys?keyStrip():icon('ShieldQuestion',15)+'Сверка'),'keys','Сверка ключей'+(call.keys?' · '+call.keys.join(' '):'')):mark
 const top=`<div class="callnav">${ib('mini','ChevronDown','Свернуть','glass',24)}${infoTop}${live()?ib('options','Ellipsis','Ещё','glass '+(camPending?'camActive':'')):'<span></span>'}</div>`
 const warn=`<div class="alerts">${call.link==='lost'?'<span class="errorchip" role="status">'+icon('WifiOff',17)+status()+'</span>':''}${errCam?btn('retryCam',icon('RefreshCw',15)+'Камера недоступна · Повторить','errorchip'):''}</div>`
 const title=live()?`<div class="elapsed">${callSignal()}${callTime()}${distant}</div>`:`<div class="calling">${status()}</div>`
 const name=`<div class="callingname">${callIdentity(p)}<div class="chronoGlass">${title}${districtText(p)}</div></div>`
 const center=`<div class="portrait"><canvas class="voiceArt" aria-hidden="true"></canvas>${avatar(p,false,'large')}</div>`
 const videoTools=call.cam?`<div class="vt" role="group" aria-label="Камера">${ib('flip','SwitchCamera',flipLabel(),'flipLens',22)}${lightControl()}</div>`:''
 const small=both?btn('swap',cameraPhoto(!local,true)+icon('ArrowLeftRight',15),'floatpip '+corner,'Поменять видео местами'):''
 const videoCenter=`<div class="overlayVideo"><div class="videoname" aria-label="${esc(p.name+' · '+info(p))}">${avatar(p,false,'small')}<span><b>${esc(p.name)}</b>${title}</span></div>${videoTools}</div>${small}`
 return `<div style="${ambience(p)}" class="full ${v?'hasvideo':''} ${call.phase} ${lockscreen?'lock':''}">
 ${v?`<div class="film">${cameraPhoto(local)}<div class="shade"></div></div>`:''}
 ${top}<div class="surface">${v?videoCenter:name+center}</div>
 <div class="bottomcall">${warn}${audioControls()}</div>
 <div class="lamp" style="--power:${call.light/100};--reach:${9+call.light*.41}px"></div></div>`
}
function compactHTML(){
 const pending=call.phase==='dial'
 const head=live()?(call.link==='lost'?'Нет связи':callTime()):status()
 const small=videoOn()?btn('resume',cameraPhoto(call.cam&&(!call.remote||call.swap))+icon('Maximize2',17)+(call.cam?'<i></i>':''),'tinyvideo '+pipCorner,'Развернуть видео'):live()?btn('resume','<span class="halo"></span>'+avatar(call.peer,false),'tinyvideo audioWindow '+pipCorner,'Развернуть звонок · '+call.peer.name):''
 return `<div class="miniline ${!live()?'waiting':call.link==='lost'?'disconnected':''}">
 <canvas class="miniArt" aria-hidden="true"></canvas>
 ${btn('resume',icon('Phone',14)+`<span>${esc(call.peer.name)}</span>`+(call.muted||call.quiet?icon('MicOff',14):'')+`<b>·</b>`+head,'backcall','Вернуться к звонку · '+call.peer.name)}</div>${small}`
}
// Capture once on dialing. Never measure the portrait on meter or mute events.
function takeContactPhoto(id){
 if(reduce.matches||tablet||profile!==id)return
 const poster=$('.detail .contactPortrait .avatar.photo')
 if(!poster)return
 const src=poster.getBoundingClientRect(),area=stage.getBoundingClientRect()
 if(src.top<area.top-6||src.top>area.top+20||src.width>area.height*.84)return
 return src
}
function dialFromProfile(src){
 const target=$('.full.dial .portrait .avatar.photo')
 if(!src||!target||reduce.matches)return
 const dest=target.getBoundingClientRect()
 if(!dest.width||!scale)return
 const x=(src.x+src.width/2-dest.x-dest.width/2)/scale
 const y=(src.y+src.height/2-dest.y-dest.height/2)/scale
 const z=src.width/dest.width
 const ease='cubic-bezier(.27,.8,.2,1)'
 animate(target,[{transform:'translate3d('+x+'px,'+y+'px,0) scale('+z+')',borderRadius:'4%',opacity:.87},{transform:'none',opacity:1,borderRadius:'50%'}],425,ease)
 for(const node of [$('.full.dial .callingname'),$('.full.dial .callnav'),$('.full.dial .staffMark'),$('.full.dial .voiceArt')]){
   animate(node,[{opacity:0},{opacity:0,offset:.46},{opacity:1}],435,ease)
 }
 animate($('.full.dial .bottomcall'),[{opacity:0,transform:'translateY(14px)'},{opacity:1,transform:'none'}],340,ease)
}
function rememberDialControls(){
 if(reduce.matches||call.mini||call.requested||!$('.full.dial'))return
 const coords={}
 for(const key of $$('.full.dial .deck [data-a]')){
  const bounds=key.getBoundingClientRect()
  coords[key.dataset.a]=bounds.left+bounds.width*.5
 }
 const panel=$('.full.dial .deckGlass')?.getBoundingClientRect()
 return {coords,panel}
}
function connectControls(before){
 if(!before||!$('.full.live')||reduce.matches)return
 const ease='cubic-bezier(.23,.77,.23,1)'
 const glass=$('.full.live .deckGlass')
 if(before.panel&&glass)fly(glass,before.panel,glass.getBoundingClientRect())
 for(const key of $$('.full.live .deck [data-a]')){
  const from=before.coords[key.dataset.a]
  if(from==null){
   animate(key,[{opacity:0,transform:'scale(.64)'},{opacity:0,offset:.24},{opacity:1,transform:'none'}],355,ease)
  }else{
   const r=key.getBoundingClientRect(),shift=(from-r.left-r.width*.5)/scale
   animate(key,[{transform:'translateX('+shift+'px)'},{transform:'none'}],355,ease)
  }
 }
}


function renderCall(anim=''){
 if(call.id||endState)stage.querySelector('.resultExit')?.remove()
 refreshMode()
 outputGrab=null;clearTimeout(routeTimer)
 releaseLight(true)
 const mini=call.mini,exists=!!call.id||!!endState
 dev.classList.toggle('incall',exists&&!mini)
 dev.dataset.bar=!mini?'':!live()?'waiting':call.link==='lost'?'lost':'active'
 const oldArt=$('.portrait canvas')
 const previous=$('.callnav .keys')
 const playing=previous&&previous.dataset.fingerprint===stripIdentity()&&!!call.keys
 const change=box.querySelector('.deck .round[data-a=route]')?.getAttribute('aria-pressed')
 const oldCamera=$('.deck [data-a=cam]')?.getAttribute('aria-pressed')
 const pre=(!videoOn()&&$('.portrait .avatar')||$('.full'))?.getBoundingClientRect(),before=($('.tinyvideo')||$('.miniline'))?.getBoundingClientRect()
 const compact=$('.compact')
 stage.classList.toggle('hasmini',mini)
 bg.inert=exists&&!mini&&!tablet
 box.hidden=mini||!exists
 if(endState)mountResult(anim==='settle')
 else box.innerHTML=mini||!exists?'':callHTML()
 if(oldArt?.dataset.channel===String(call.id)&&$('.portrait canvas'))$('.portrait canvas').replaceWith(oldArt)
 if($('.portrait canvas'))$('.portrait canvas').dataset.channel=String(call.id)
 compact.innerHTML=mini?compactHTML():''
 if(headset&&$('.deck [data-a=route]'))$('.deck [data-a=route]').setAttribute('aria-expanded','false')
 if($('.callnav .keys')){
   if(playing)$('.callnav .keys').replaceWith(previous)
   else $('.callnav .keys').dataset.fingerprint=stripIdentity()
   spinReels()
 }
 if(!call.keys)spunFor=''
 if(change!=null&&$('.deck .round[data-a=route]')?.getAttribute('aria-pressed')!==change)glideControl('route')
 if(oldCamera!=null&&$('.deck [data-a=cam]')?.getAttribute('aria-pressed')!==oldCamera)glideControl('cam')
 if(endState){mountStreams();coverSync();drawMeter();return}
 if(anim==='mini'&&pre&&mini){
   const el=$('.tinyvideo'),band=$('.miniline')
   if(el){
     const t=el.getBoundingClientRect(),zoom=Math.min(4,pre.width/t.width)
     const dx=(pre.left-t.left+(pre.width-t.width)*.5)/scale,dy=(pre.top-t.top+(pre.height-t.height)*.5)/scale
     animate(el,[{transform:`translate3d(${dx}px,${dy}px,0) scale(${zoom})`,borderRadius:videoOn()?'10px':'48%'},{transform:'translate3d(0,0,0) scale(.978)',offset:.83},{transform:'none'}],440,'cubic-bezier(.21,.76,.19,1)')
   }
   animate(band,[{transform:'translateY(-56px)'},{transform:'translateY(2px)',offset:.8},{transform:'none'}],380,'cubic-bezier(.18,.7,.25,1)')
   animate(bg,[{opacity:.42,transform:'translateY(-28px)'},{opacity:1,transform:'none'}],320)
 }else if(anim==='resume'&&before&&$('.full')){
   const el=$('.full'),b=el.getBoundingClientRect()
   const dx=(before.x-b.x+(before.width-b.width)*.5)/scale,dy=(before.y-b.y+(before.height-b.height)*.5)/scale
   const z=Math.min(1,before.width/b.width)
   animate(el,[{transform:`translate3d(${dx}px,${dy}px,0) scale(${z})`,borderRadius:'80px',opacity:.68},{opacity:1,offset:.3},{transform:'none',opacity:1,borderRadius:'0px'}],395)
 }
 else if(anim==='new'&&call.phase==='ring')entrance()
 else if(anim==='new')animate($('.full'),[{opacity:0,transform:'translateY(12px) scale(.972)'},{opacity:1,transform:'none'}],340)
 else if(anim==='video')animate($('.film,.portrait'),[{opacity:.4,transform:'scale(1.035)'},{opacity:1,transform:'none'}],330)
 else if(anim==='swap')animate($('.film'),[{opacity:.5,transform:'scale(.98)'},{opacity:1,transform:'none'}],250)
 if(mini||!exists)markRead()
 mountStreams();coverSync()
 drawMeter()
}


;
// Route selection is part of the call controls. Leave the active call, the
// media tree and the hang-up button in place throughout the interaction.
let outputGrab=null
function updateOutputButton(){
 const button=$('.deck [data-a=route]')
 if(!button)return
 const active=routeName!=='Телефон'
 button.setAttribute('aria-label',routeButtonLabel())
 button.setAttribute('aria-pressed',String(active))
 button.classList.toggle('active',active)
 button.querySelector('i').innerHTML=icon(routeI(),27)
}
function outputSelection(rail,n,soft=true){
 const options=rail.querySelectorAll('button')
 const lens=rail.firstElementChild
 if(!options[n])return
 const before=lens.getBoundingClientRect()
 const old=Number(rail.dataset.point)
 rail.dataset.point=n
 options.forEach((v,i)=>v.classList.toggle('hot',i===n))
 lens.style.transform='translate3d('+100*n+'%,0,0)'
 if(soft&&!reduce.matches&&n!==old){
   lens.getAnimations().forEach(a=>a.cancel())
   const after=lens.getBoundingClientRect(),dx=(before.x-after.x)/scale
   animate(lens,[{transform:'translateX('+((after.x-rail.getBoundingClientRect().x)/scale+dx)+'px)'},{transform:'translateX('+(100*n)+'%) scaleX(1.035)',offset:.74},{transform:lens.style.transform}],194)
 }
}
function expandOutputs(focus=false){
 const deck=$('.deck'),src=deck?.querySelector('[data-a=route]')
 deck?.querySelector('.routeRail.leaving')?.remove()
 if(!src||!headset||deck.querySelector('.routeRail')||panel||call.mini||!call.id)return
 clearTimeout(routeTimer)
 const choices=routeChoices(),n=choices.findIndex(([a])=>a===routeName)
 if(n<0)return
 const rail=document.createElement('div')
 rail.className='routeRail'
 rail.setAttribute('role','group')
 rail.setAttribute('aria-label','Устройство для разговора')
 rail.style.setProperty('--routes',choices.length)
 rail.innerHTML='<i class="routeLens" aria-hidden="true"></i>'+choices.map(([a,t,k],i)=>btn('choose:'+a,icon(k,24)+'<span>'+esc(t)+'</span>','outputKey',t,'aria-pressed="'+(i===n)+'"')).join('')
 deck.insertBefore(rail,deck.querySelector('.round'))
 deck.classList.add('routing')
 src.setAttribute('aria-expanded','true')
 src.setAttribute('aria-label','Свернуть выбор устройства')
 src.querySelector('i').innerHTML=icon('AudioRoute',27)
 animate(src.querySelector('svg'),[{opacity:.18,transform:'scale(.64)'},{opacity:1,transform:'none'}],205)
 outputSelection(rail,n,false)
 const keys=rail.querySelectorAll('button')
 animate(rail,[{opacity:0,transform:'translateY(45%) scale(.84,.5)'},{opacity:1,transform:'translateY(-1%) scale(1.002)',offset:.83},{opacity:1,transform:'none'}],340,'cubic-bezier(.22,.78,.26,1)')
 keys.forEach((b,i)=>animate(b,[{opacity:0,transform:'translateY(11px) scale(.8)'},{opacity:1,transform:'translateY(-1px) scale(1.02)',offset:.76},{opacity:1,transform:'none'}],267+Math.abs(i-n)*28))
 if(focus)keys[n].focus({preventScroll:true})
}
function collapseOutputs(keyboard=false){
 const rail=$('.deck .routeRail:not(.leaving)')
 outputGrab=null
 clearTimeout(routeTimer)
 if(!rail)return
 const deck=rail.parentElement
 const src=deck.querySelector('[data-a=route]')
 const focused=keyboard||rail.contains(document.activeElement)
 if(focused)src.focus({preventScroll:true})
 rail.inert=true
 rail.classList.add('leaving')
 deck.classList.remove('routing')
 src.setAttribute('aria-expanded','false')
 updateOutputButton()
 animate(src.querySelector('svg'),[{opacity:.3,transform:'scale(.69)'},{opacity:1,transform:'none'}],210)
 if(!reduce.matches){
   const anim=animate(rail,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(55%) scale(.77,.54)'}],165,'cubic-bezier(.45,.1,.76,1)')
   if(anim){anim.finished.then(()=>rail.remove(),()=>rail.remove());return}
 }
 rail.remove()
}
function pickOutput(name){
 const rail=$('.deck .routeRail:not(.leaving)')
 if(!rail||!headset||!call.id)return
 const n=routeChoices().findIndex(([v])=>v===name)
 if(n<0)return
 const was=routeName
 engineRoute(name)
 outputSelection(rail,n)
 rail.querySelectorAll('button').forEach((v,i)=>v.setAttribute('aria-pressed',String(i===n)))
 clearTimeout(routeTimer)
 if(reduce.matches||was===name){collapseOutputs();return}
 routeTimer=setTimeout(()=>{if(rail.isConnected)collapseOutputs()},192)
}
function railPosition(rail,x,y){
 const rect=rail.getBoundingClientRect()
 if(x<rect.left-6||x>rect.right+6||y<rect.top-32||y>rect.bottom+32)return -1
 const count=rail.querySelectorAll('button').length
 return Math.min(count-1,Math.max(0,Math.floor(count*(x-rect.left)/rect.width)))
}
root.addEventListener('pointerdown',e=>{
 if(e.button!==0||!e.isPrimary)return
 const rail=$('.deck .routeRail:not(.leaving)')
 if(!rail)return
 if(e.target.closest('[data-a=route],.micControl,[data-a=cam].locked'))return
 if(!rail.contains(e.target)){collapseOutputs();return}
 clearTimeout(routeTimer)
 const at=routeChoices().findIndex(([s])=>s===routeName)
 outputGrab={id:e.pointerId,x:e.clientX,y:e.clientY,at,n:at,slide:false,rail}
},true)
root.addEventListener('pointermove',e=>{
 const g=outputGrab
 if(!g||g.id!==e.pointerId||!g.rail.isConnected)return
 if(!g.slide&&Math.hypot(e.clientX-g.x,e.clientY-g.y)<7*scale)return
 if(!g.slide){g.rail.setPointerCapture(e.pointerId);g.slide=true}
 const n=railPosition(g.rail,e.clientX,e.clientY)
 if(n===g.n)return
 g.n=n
 if(n>=0)haptic()
 outputSelection(g.rail,n<0?g.at:n)
})
function endOutputGesture(e){
 const g=outputGrab
 if(!g||g.id!==e.pointerId)return
 outputGrab=null
 if(!g.rail.isConnected)return
 if(e.type==='pointercancel'){outputSelection(g.rail,g.at);return}
 if(!g.slide)return
 const n=railPosition(g.rail,e.clientX,e.clientY)
 if(n<0){outputSelection(g.rail,g.at);return}
 pickOutput(routeChoices()[n][0])
 remember()
}
root.addEventListener('pointerup',endOutputGesture)
root.addEventListener('pointercancel',endOutputGesture)
root.addEventListener('keydown',e=>{
 const rail=e.target.closest('.routeRail')
 if(!rail||!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
 e.preventDefault()
 const items=[...rail.querySelectorAll('button')]
 const index=items.indexOf(e.target)
 const n=e.key==='Home'?0:e.key==='End'?items.length-1:index+(e.key==='ArrowRight'?1:-1)
 items[(n+items.length)%items.length].focus({preventScroll:true})
})


;

// Transient controls stay attached to their own call. No full-screen scrim or second call surface.
function chooseReply(index,el){
 const options=el?.closest('.inlineReplies')
 if(!options||!box.contains(options)||call.phase!=='ring'||options.dataset.session!==String(call.id)||!quickReply[role]?.[index]||options.inert)return
 options.inert=true
 decline(quickReply[role][index])
}



// The call, the red button and the answer gesture stay mounted. Only the message surface widens.
function toggleReplies(){
 if(!call.id||call.phase!=='ring'||panel)return
 const area=box.querySelector('.inways'),toggle=area?.querySelector('.answerText')
 if(!toggle)return
 const list=area.querySelector('.inlineReplies')
 if(list){
   const focused=list.contains(shadow.activeElement)
   list.inert=true
   list.setAttribute('aria-hidden','true')
   list.querySelectorAll('button').forEach(button=>button.removeAttribute('data-a'))
   list.classList.replace('inlineReplies','closingReplies')
   const fx=animate(list,[{opacity:getComputedStyle(list).opacity},{opacity:0}],104,'ease-out')
   if(fx)fx.finished.then(()=>list.remove(),()=>list.remove());else list.remove()
   area.classList.remove('choosingReply')
   toggle.inert=false
   toggle.setAttribute('aria-expanded','false')
   if(focused)toggle.focus({preventScroll:true})
   markScene(lockscreen?'locked':call.requested?'vRing':call.peer?.pic<0?'bareRing':'ring')
   return
 }
 const phrases=quickReply[role]
 if(!phrases?.length)return
 area.querySelector('.closingReplies')?.remove()
 const keyboard=toggle.matches(':focus-visible')
 const options=document.createElement('div')
 options.className='inlineReplies'
 options.dataset.session=String(call.id)
 options.dataset.count=String(phrases.length)
 options.setAttribute('role','group')
 options.setAttribute('aria-label','Отклонить вызов и отправить ответ')
 options.innerHTML=phrases.map((msg,i)=>btn('say:'+i,'<span>'+esc(msg)+'</span>','replyPhrase','Отклонить вызов и отправить «'+msg+'»')).join('')
 toggle.setAttribute('aria-expanded','true')
 toggle.inert=true
 area.classList.add('choosingReply')
 area.querySelector('.answers').after(options)
 // During the morph a second tap on the original icon cannot send a reply.
 options.inert=true
 const enable=()=>{
   if(!options.isConnected||!options.classList.contains('inlineReplies'))return
   options.inert=false
   if(keyboard&&(!root.contains(shadow.activeElement)||shadow.activeElement===toggle))
     options.querySelector('button').focus({preventScroll:true})
 }
 const reveal=animate(options,[{opacity:0},{opacity:0,offset:.36},{opacity:1}],196,'linear')
 if(reveal)reveal.finished.then(enable,enable);else enable()
 for(const label of options.querySelectorAll('button')){
   animate(label,[{transform:'translateX(7px)'},{transform:'none'}],275,'cubic-bezier(.27,.75,.19,1)')
 }
 markScene('reply')
}


;

// The call model is already closed. Keep just the identity and the final visual envelope.
const returnAfter=3200
function mayRepeat(s){
 return !!s&&!call.id&&allowed(s.p.id)&&!['forbidden','offline'].includes(s.reason)
  &&!['forbidden','offline'].includes(C.route(people[s.p.id]))&&(role!=='driver'||shift)
}
function endedHtml(){
 const s=endState,p=s.p
 const warn=['broken','busy','failed','forbidden'].includes(s.reason)
 const symbol=({busy:'PhoneOff',forbidden:'Ban',broken:'WifiOff',offline:'WifiOff',failed:'CircleAlert',timeout:'PhoneMissed'})[s.reason]||'EndCall'
 const status=`<div class="chronoGlass" role="status" aria-atomic="true">
   <span class="endStatus${warn?' issue':''}">${icon(symbol,17)}<span>${esc(reason[s.reason])}</span>${s.time?`<time>${esc(s.time)}</time>`:''}</span>
   ${s.reply?`<small class="endReply">${icon('Reply',14)}${esc(s.reply)}</small>`:''}</div>`
 const again=mayRepeat(s)?btn('again',`<i>${icon('Phone',29)}</i><span>Перезвонить</span>`,'afterKey retry','Перезвонить · '+p.name):''
 const progress=s.auto?'<svg class="returnArc" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29.5" transform="rotate(-90 32 32)" pathLength="100" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round"/></svg>':''
 const done=btn('closeEnd',`<i>${icon('Check',29)}${progress}</i><span>Готово</span>`,'afterKey done','Готово')
 return `<div style="${ambience(p)}" class="full finished" data-result="${esc(s.reason)}">
   <div class="callnav" aria-hidden="true"><span></span>${mark}<span></span></div>
   <div class="surface outcome">
    <div class="callingname">${callIdentity(p)}${status}</div>
    <div class="portrait"><canvas class="voiceArt" aria-hidden="true"></canvas>${avatar(p,false,'large')}</div>
   </div>
   <div class="bottomcall"><div class="endactions">${again}${done}</div></div></div>`
}
function mountResult(transition){
 const s=endState
 const previous=transition?box.querySelector('.full'):null
 const portrait=previous?.querySelector('.portrait')
 const title=previous?.querySelector('.contactLine')
 const face=portrait?.querySelector('.avatar')?.getBoundingClientRect()
 const name=title?.getBoundingClientRect()
 const end=previous?.querySelector('.deck [data-a=end] i')?.getBoundingClientRect()
 const fromRing=!!previous?.classList.contains('ring')
 const fromVideo=!!previous?.classList.contains('hasvideo')
 const wrap=document.createElement('template')
 wrap.innerHTML=endedHtml()
 const next=wrap.content.firstElementChild
 if(portrait){
  portrait.getAnimations({subtree:true}).forEach(a=>a.cancel())
  next.querySelector('.portrait').replaceWith(portrait)
 }
 if(title)next.querySelector('.contactLine').replaceWith(title)
 // Retain the same background surface for both audio and the outgoing call.
 if(previous){
   previous.className=next.className
   previous.style.cssText=next.style.cssText
   previous.dataset.result=s.reason
   previous.replaceChildren(...next.children)
 }else box.replaceChildren(next)
 const sceneEl=box.firstElementChild
 const arc=sceneEl.querySelector('.returnArc circle')
 const smooth=!reduce.matches
 if(s.auto){
   if(smooth&&arc?.animate)arc.animate([{strokeDashoffset:0},{strokeDashoffset:100}],{duration:returnAfter,easing:'linear',fill:'forwards'})
   const keep=()=>{
     if(endState!==s||!s.auto)return
     clearTimeout(autoTimer);s.auto=false
     arc?.parentElement?.remove()
   }
   sceneEl.addEventListener('pointerdown',keep,{once:true})
   sceneEl.addEventListener('focusin',keep,{once:true})
   autoTimer=setTimeout(()=>{if(endState===s&&s.auto&&!call.id)closeEnd()},returnAfter)
 }
 if(!smooth)return
 const ease='cubic-bezier(.19,.8,.2,1)'
 const carry=(el,from,ms,relative=el)=>{
  if(!el||!from?.width)return
  const to=relative.getBoundingClientRect()
  if(!to.width)return
  const x=(from.left-to.left+(from.width-to.width)/2)/scale
  const y=(from.top-to.top+(from.height-to.height)/2)/scale
  const z=from.width/to.width
  if(Math.abs(x)+Math.abs(y)<.6&&Math.abs(z-1)<.01)return
  animate(el,[{transform:`translate(${x}px,${y}px) scale(${z})`},{transform:'none'}],ms,ease)
 }
 if(portrait)carry(portrait,face,420,portrait.querySelector('.avatar'))
 else animate($('.portrait'),[{opacity:.18,transform:'scale(.93)'},{opacity:1,transform:'none'}],430,ease)
 carry($('.outcome .contactLine'),name,390)
 if(fromVideo){
   // Fade the new contact colors over a neutral surface. Do not retain video frames.
   const fade=document.createElement('span')
   fade.className='videoFade';fade.setAttribute('aria-hidden','true')
   sceneEl.prepend(fade)
   const fx=animate(fade,[{opacity:.94},{opacity:0}],285,ease)
   if(fx)fx.finished.then(()=>fade.remove(),()=>fade.remove());else fade.remove()
 }
 if(!previous||fromRing||fromVideo)animate($('.finished .callnav'),[{opacity:0},{opacity:1}],330)
 if(!title)animate($('.outcome .contactLine'),[{opacity:0,transform:'translateY(-5px)'},{opacity:1,transform:'none'}],310)
 animate($('.endStatus'),[{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],250)
 const repeat=$('.endactions .retry')
 animate(repeat,[{opacity:0,transform:'translate(12px,5px) scale(.92)'},{opacity:1,transform:'none'}],300,ease)
 const done=$('.endactions .done')
 if(end){
   carry(done.querySelector('i'),end,340)
   animate(done.querySelector('i'),[{backgroundColor:'#db4844'},{backgroundColor:'transparent'}],320)
   animate(done.querySelector('span'),[{opacity:0},{opacity:1}],315)
 }else animate(done,[{opacity:0,transform:'translate(-8px,5px) scale(.94)'},{opacity:1,transform:'none'}],295,ease)
 animate(done.querySelector('.i-Check path'),[{strokeDasharray:32,strokeDashoffset:32},{strokeDasharray:32,strokeDashoffset:0}],370)
}


;

const option=(a,i,t,s='',v=false)=>btn(a,icon(i,21)+`<span>${t}</span>`+(s?`<small>${s}</small>`:'')+icon(v?'Check':'ChevronRight',18),'option '+(v?'selected':''))
function openPanel(n,source){
 dismissal=null
 if(panel==='keys'&&$('.callnav .keys'))$('.callnav .keys').style.visibility=''
 const keyChange=['keys','tones'].includes(panel)||['keys','tones'].includes(n)
 panel=n
 if(keyChange)drawMeter()
 if(!n){layers.innerHTML='';layers.className='layers';stage.querySelectorAll('.compact,.session').forEach(el=>el.inert=false);bg.inert=!!(call.id&&!call.mini||endState)&&!tablet;markRead();return}
 let title='',html='',tall=false
 switch(n){
 case 'more':title='Телефон'
 html=(role==='star'?option('fav','Star','Избранные')+option('quick','Zap','Быстрый вызов',people[quick]?esc(people[quick].name):'Выбрать'):'')+option('permissions','Mic','Микрофон и камера');break
 case 'quick':case 'fav':case 'new':tall=true;title=n==='fav'?'Избранные':n==='quick'?'Быстрый вызов':'Новый звонок'
 html=`<div class="scrollchoices">${groupList(n==='new'?'dial':n+'pick')}</div>`+(n==='fav'?btn('doneFav','Готово','fill'):'');break
 case 'keys':
 title=call.keys?'Сверка ключей':'Ключи недоступны'
 const caption=call.e2eeActive?`<div class="keyCaption">${icon('KeyPrivacy',17)}Сквозное шифрование</div>`:''
 html=call.keys?`${caption}<div class="keydetail">${keyStrip(true)}</div><p class="keyCopy">Сверьте эмодзи и их порядок</p>`:'<p>Сверка пока недоступна</p>';break
 case 'options':title='Разговор'
 html='<div class="callContext">'+esc(call.peer.name)+' · '+esc(info(call.peer))+'</div>'+(hasDriverControl()?option('driver',call.remote?'VideoOff':'CarFront',driverCamNext()?'Включить камеру водителя':'Выключить камеру водителя'):'')+option('keys',call.e2eeActive?'LockKeyhole':'ShieldQuestion','Сверка ключей',call.keys?'4 символа':'Недоступна')+(call.cam?option('flip','SwitchCamera','Сменить камеру'):'')+option('mini','Minimize2','Свернуть');break
 case 'permissions':title='Микрофон и камера'
 html=option('micOK','Mic','Микрофон',micWord(),micHave())+option('camOK','Video','Камера',camWord(),camHave());break
 default:return openPanel('')
 }
 const previous=$('.sheet'),has=!!previous,from=source?.getBoundingClientRect()
 const heading=['keys','options','more'].includes(n)?'':`<div class="sheetTitle"><h2>${title}</h2>${n==='fav'?'':ib('dismiss','X','Закрыть','plain',19)}</div>`
 layers.innerHTML=`<div class="scrim" data-a="dismiss"></div><section role="dialog" aria-modal="true" aria-label="${title}" class="sheet ${tall?'tall':''} ${n}" ${n==='keys'?'data-a="dismiss"':''}>${heading}${html}</section>`
 layers.className='layers showing '+n+'layer'
 bg.inert=box.inert=$('.compact').inert=true
 const el=$('.sheet'),r=el.getBoundingClientRect()
 if(n==='keys'&&call.keys){keyFlight();return}
 if(from&&from.width&&!has)el.style.transformOrigin=((from.x+from.width/2-r.x)/scale)+'px '+((from.y+from.height/2-r.y)/scale)+'px'
 animate(el,[{opacity:0,transform:has?'translateX(12px)':'scale(.81)'},{opacity:1,transform:'none'}],has?200:370)
 animate($('.scrim'),[{opacity:has?1:0},{opacity:1}],220)
}


;

// Motion is keyed to the identity of a negotiated set, never to the timer redraw.
let spunFor='', dismissal=null
const stripIdentity=()=>call.keys?[call.id,...call.keys].join('|'):''
function spinReels(){
 const target=$('.callnav .keys')
 const identity=stripIdentity()
 if(!target||!identity||identity===spunFor||reduce.matches||panel==='keys')return
 spunFor=identity
 // Two faces of one reel. Each glyph turns away in full before it wraps at zero opacity.
 // The slot stays fixed so the expanded key always flies from the same centre.
 const face=(offset,y,angle,opacity)=>({
   offset,opacity,transform:`translateY(${y}px) rotateX(${angle}deg)`
 })
 const enter=t=>face(t,-15,76,0),front=t=>face(t,0,0,1),leave=t=>face(t,15,-76,0)
 const rise=t=>face(t,-8.6,48,.46),fall=t=>face(t,8.6,-48,.46)
 const primary=[
   enter(0),rise(.052),front(.105),fall(.162),leave(.22),
   enter(.225),rise(.287),front(.35),fall(.422),leave(.495),
   enter(.5),rise(.608),front(.75),
   face(.84,1.3,-4,1),face(.93,-.35,1,1),front(1)
 ]
 const passing=[
   enter(0),enter(.105),rise(.162),front(.22),fall(.287),leave(.35),
   enter(.355),rise(.422),front(.495),fall(.608),leave(.75),leave(1)
 ]
 target.querySelectorAll('.roller').forEach((slot,i)=>{
   const timing={duration:485+i*56,delay:36*i,fill:'backwards'}
   slot.querySelector('b').animate(primary,timing)
   slot.querySelector('em').animate(passing,timing)
 })
}
function keyFlight(reverse=false,callback){
 const strip=$('.callnav .keys'),sheet=$('.sheet.keys'),overlay=$('.scrim'),big=$$('.keydetail span'),little=$$('.roller')
 if(!sheet||reduce.matches||!strip||little.length!==4||big.length!==4){callback?.();return}
 const duration=reverse?285:430
 const offsets=little.map((el,i)=>{
 const a=el.getBoundingClientRect(),b=big[i].getBoundingClientRect()
 return `translate3d(${(a.left+a.width/2-b.left-b.width/2)/scale}px,${(a.top+a.height/2-b.top-b.height/2)/scale}px,0) scale(${a.height/b.height})`
 })
 const timing={duration,fill:'both',easing:reverse?'cubic-bezier(.37,0,.4,1)':'cubic-bezier(.19,.89,.26,1)'}
 const run=(el,frames,opts={})=>el.animate(reverse?[...frames].reverse():frames,{...timing,...opts})
 strip.style.visibility='hidden'
 let arr=big.map((el,i)=>run(el,[{transform:offsets[i]},{transform:'translate3d(0,0,0) scale(1)'}],{delay:(i===0||i===3)?0:12}))
 arr.push(run(overlay,[{opacity:0},{opacity:1}]))
 // Let the symbols pass the heading before revealing the text.
 for(const line of sheet.querySelectorAll('.keyCaption,.keyCopy')){
   const dy=line.classList.contains('keyCaption')?-3:3
   arr.push(run(line,[{opacity:0,transform:'translateY('+dy+'px)'},{opacity:1,transform:'none'}],
     {duration:reverse?82:176,delay:reverse?0:252}))
 }
 if(reverse)Promise.allSettled(arr.map(a=>a.finished)).then(()=>{if(sheet.isConnected){strip.style.visibility='';callback?.()}})
}
function dismissPanel(){
 if(dismissal)return
 if(panel==='keys'&&call.keys&&!reduce.matches){dismissal=true;keyFlight(true,()=>{dismissal=false;openPanel('')});return}
 const el=$('.sheet')
 if(!el||reduce.matches){openPanel('');return}
 dismissal=true
 const fade=animate(el,[{opacity:1,transform:'none'},{opacity:0,transform:'scale(.96) translateY(13px)'}],155)
 animate($('.scrim'),[{opacity:1},{opacity:0}],160)
 if(fade)fade.finished.then(()=>{if(el.isConnected){dismissal=false;openPanel('')}}).catch(()=>{});else openPanel('')
}
function moveTabs(basis){
 const el=$('.dock .lens')
 if(!basis||!el||!el.offsetWidth)return
 const b=el.getBoundingClientRect(),dx=(basis.x-b.x+(basis.width-b.width)/2)/scale
 if(Math.abs(dx)<1)return
 animate(el,[{transform:`translateX(${dx}px)`},{offset:.5,transform:`translateX(${dx*.29}px) scaleX(1.13) scaleY(.95)`},{offset:.84,transform:`translateX(${-dx*.014}px) scaleX(.985) scaleY(1.01)`},{transform:'none'}],365,'cubic-bezier(.27,.65,.25,1)')
}
function revealSearch(show){
 const field=$('.search'),b=$('.title [data-a=lookup]'),fr=b.getBoundingClientRect(), old=$('.feed').getBoundingClientRect()
 if(show){
    labUse=true;field.classList.add('searchon')
    const r=field.getBoundingClientRect()
    field.style.transformOrigin='88% center'
    animate(field,[{transform:`translateY(${(fr.y-r.y)/scale}px) scale(.12,.92)`,opacity:0},{transform:'scale(1)',opacity:1}],330)
    animate($('.title [data-a=lookup] svg'),[{transform:'rotate(-35deg) scale(.6)'},{transform:'none'}],285)
    field.querySelector('input').focus({preventScroll:true})
 }else{
    labUse=false;query='';renderBase()
 }
 const dy=(old.y-$('.feed').getBoundingClientRect().y)/scale
 for(const el of $$('.pins,.priority,.segments,.feed'))if(!el.hidden)animate(el,[{transform:`translateY(${dy}px)`},{transform:'none'}],305)
}
function jumpList(changed=true){
 const items=$$('.feed .row').slice(0,7)
 if(!reduce.matches)items.forEach((v,i)=>v.animate([{opacity:.12,transform:`translateY(${changed?9:4}px)`},{opacity:1,transform:'none'}],{duration:changed?245:155,delay:i*(changed?19:8),fill:'backwards',easing:'cubic-bezier(.21,.79,.25,1)'}))
}

function glideControl(a){
 const el=$('.deck [data-a='+a+'] i')
 if(el)animate(el,[{transform:'scale(.82)'},{transform:'scale(1.055)',offset:.64},{transform:'none'}],280)
}

;
// The same control receives the initial press and the entire vertical gesture.
// No dialog, focus change, event forwarding, cloned video or frame timer.
let lightTimer=0,lightHold=0,lastLight=50,lastTorch=50
const currentLevel=()=>call.back?call.torchLevel:call.light
const savedLevel=()=>call.back?lastTorch:lastLight
const clampLevel=value=>Math.max(0,Math.min(100,Math.round(value)))
const lightLabel=value=>(call.back?'Фонарик':'Подсветка экрана')+' · '+(value?value+'%':'выкл')+'. Удерживайте и ведите вверх или вниз'
function lightControl(){
 const lines='<i></i>'.repeat(31),level=currentLevel(),glyph=call.back?call.torch?'FlashlightOn':'Flashlight':'Sun'
 return btn('light','<span class="sun">'+icon(glyph,22)+'</span><span class="ticks" aria-hidden="true">'+lines+'</span>','lightKey'+(call.back?' rearKey':'')+(level?' lit':''),lightLabel(level),'aria-pressed="'+!!level+'" data-level="'+level+'" aria-keyshortcuts="ArrowUp ArrowDown Home End"')
}
function releaseLight(immediate=false){
 clearTimeout(lightHold);clearTimeout(lightTimer)
 const el=$('.lightKey')
 if(!el)return
 const collapse=()=>{el.classList.remove('holding');el.style.removeProperty('--anchor')}
 if(immediate)collapse()
 else lightTimer=setTimeout(collapse,1000)
}
function updateLight(el,v,pulse=false){
 if(!el?.isConnected||!call.cam||call.mini)return
 const prev=currentLevel()
 if(call.back){
   act('torch',engineTorch(clampLevel(v)),{available:true})
   if(call.torchLevel)lastTorch=call.torchLevel
   if(!!prev!==call.torch)el.firstElementChild.innerHTML=icon(call.torch?'FlashlightOn':'Flashlight',22)
 }else{
   act('light',clampLevel(v))
   if(call.light)lastLight=call.light
 }
 const value=currentLevel(),ratio=value/100
 el.dataset.level=value
 if(pulse&&Math.floor(prev/25)!==Math.floor(value/25)){
    const now=performance.now()
    if(now-(el.lastTick||0)>90){haptic('selection');el.lastTick=now}
 }
 const glow=call.back?null:$('.lamp')
 if(call.back)for(const frame of $$('.session .localRear'))frame.style.setProperty('--beam',ratio)
 glow?.style.setProperty('--power',ratio)
 glow?.style.setProperty('--reach',Math.round(9+ratio*41)+'px')
 el.classList.toggle('lit',!!value)
 el.setAttribute('aria-pressed',String(!!value))
 el.setAttribute('aria-label',lightLabel(value))
 el.style.setProperty('--baton',(1-ratio)*100+'%')
 if(!el.classList.contains('holding'))return
 let i=0
 for(const line of el.lastElementChild.children){
    const d=Math.abs(30*(1-ratio)-i),near=Math.exp(-d*d*.16)
    const w=(i%5===0? .40:.23)+near*(i%5===0?.60:.77)
    line.style.transform='scale('+w.toFixed(3)+','+(1+near*.6).toFixed(2)+')'
    line.style.opacity=d<=.6?1:i>=30*(1-ratio)?.82:.36+.4*near
    line.classList.toggle('focus',d<=.6)
    i++
 }
}
function beginLight(g){
 const el=g.el
 if(!el?.isConnected||!call.cam||call.mini)return
 clearTimeout(lightTimer);clearTimeout(lightHold)
 const value=currentLevel()||savedLevel()
 const box=el.getBoundingClientRect(),area=el.closest('.full').getBoundingClientRect(),deck=el.closest('.full').querySelector('.deck')?.getBoundingClientRect()
 const finger=g.y===undefined?0:Math.min(22,Math.max(-22,(g.y-box.top-box.height/2)/scale))
 const center=box.top+box.height/2+scale*finger
 const up=(center-area.top)/scale-8,down=((deck?.top??area.bottom)-center)/scale-12
 const fraction=value/100
 const travel=Math.max(54,Math.min(190,up/Math.max(.001,1-fraction),down/Math.max(.001,fraction)))
 const anchor=(fraction-.5)*travel
 g.span=travel;g.base=value;g.tracking=true
 el.style.setProperty('--travel',travel+'px')
 el.style.setProperty('--anchor',(anchor+finger)+'px')
 el.classList.add('holding')
 updateLight(el,value)
 if(!g.demo)haptic('medium')
}
function grabLight(g){
 clearTimeout(lightTimer);clearTimeout(lightHold)
 const el=g.el
 if(el.classList.contains('holding')){
   const b=el.lastElementChild.getBoundingClientRect()
   g.span=b.height/scale
   g.base=clampLevel(100*(b.bottom-g.y)/b.height)
   g.tracking=true
   updateLight(el,g.base)
 }else lightHold=setTimeout(()=>{if(gesture===g)beginLight(g)},300)
}
function moveLight(g,dy){
 if(!g.tracking&&Math.abs(dy)>7)beginLight(g)
 if(g.tracking&&g.span)updateLight(g.el,g.base-100*dy/g.span,true)
}
function toggleLight(){
 const el=$('.lightKey')
 if(!el||performance.now()<(el.suppressUntil||0))return
 releaseLight(true)
 updateLight(el,currentLevel()?0:savedLevel())
}
root.addEventListener('keydown',e=>{
 const el=e.target.closest('.lightKey')
 if(!el)return
 const values={ArrowUp:currentLevel()+5,ArrowDown:currentLevel()-5,Home:0,End:100}
 if(!(e.key in values))return
 e.preventDefault()
 if(!el.classList.contains('holding'))beginLight({el,demo:true})
 updateLight(el,values[e.key],true)
 releaseLight()
})
root.addEventListener('contextmenu',e=>{if(e.target.closest('.lightKey,.person'))e.preventDefault()})
document.addEventListener('visibilitychange',()=>{if(document.hidden)releaseLight(true)})

;
// ── управление: на месте ui/actions.js пакета ─────────────────────────────────
function cancelPending(){
 for(let t of [autoTimer,linkTimer,answerTimer,ackTimer,cameraTimer,holdTimer,routeTimer])clearTimeout(t)
 notify('');camPending=requestShown=errCam=lockscreen=false
}
const engineCall=()=>{const c=engine();return c&&c.call?c.call:null}
function beginCall(p,dir,video,way){
 cancelPending();endState=null;nowCall=++seq
 call={...C.blank(),role,id:nowCall,peer:p,requested:!!video,dir,phase:dir==='in'?'ring':'dial',grant:role!=='driver'||p.role==='star',via:way||null}
 corner='tr';pipCorner='br';lv.me=lv.peer=0
 resetFacts();factsFromEngine()
}
function factsFromEngine(){
 const c=engine()
 if(!c)return
 try{
  E.camOk=!!(c.camAllowed&&c.camAllowed());E.camKnown=E.camOk;E.canGrant=!!(c.canGrantCam&&c.canGrantCam())
  E.cam=!!(c.camLive&&c.camLive());E.facing=c.facing==='environment'?'environment':'user'
  E.quality=c.quality||'';E.safe=Array.isArray(c.safety)?c.safety:null
 }catch(e){}
}
// Пока движок связь не измерил, полоски серые: «хорошей» её до замера не называем.
function qualityMark(){
 const wait=E.quality?'':'wait'
 if(dev.dataset.q===wait)return
 dev.dataset.q=wait
 for(const el of $$('.signal.ok'))el.setAttribute('aria-label',wait?'Связь измеряется':'Хорошая связь')
}
// Своя камера. Слово о ней сервер присылает с ответом на звонок; до него на кнопке то же
// правило, что у сервера по умолчанию: заперта только камера водителя в разговоре с оператором.
const camFree=()=>E.camKnown?E.camOk:role!=='driver'||!!(call.peer&&call.peer.role==='star')
// Привести call к тому, что сказал движок. Перерисовка — только если что-то и правда сменилось
// (или force: сменилась сама стадия звонка).
function syncCall(force){
 if(!call.id)return
 const on=call.phase==='live'
 const cam=on&&E.cam,remote=on&&E.rcam&&E.rvideo,back=cam&&E.facing==='environment'
 const lit=cam&&back&&!call.mini&&call.torch
 const c=engine()
 if(c&&c.camAllowed)E.camOk=!!c.camAllowed()
 const next={...call,cam,remote,back,grant:camFree(),quiet:on&&!E.rmic,muted:E.muted,
  link:!on?'ok':E.rejoin?'lost':E.quality==='weak'||E.quality==='bad'?'weak':'ok',
  swap:call.swap&&cam&&remote,torch:lit,torchLevel:lit?call.torchLevel:0,light:cam&&!back&&!call.mini?call.light:0,
  keys:on&&!E.rejoin&&Array.isArray(E.safe)&&E.safe.length===4&&E.safe.every(x=>typeof x==='string'&&x.trim())?E.safe.slice():null}
 // Смайлики движок считает из ключей уже установленного защищённого соединения и только
 // для этого звонка; нет их (связь собирается заново, звонок сменился) — нет и подписи.
 next.e2eeActive=!!next.keys
 const video=next.cam!==call.cam||next.remote!==call.remote
 const same=!video&&next.back===call.back&&next.grant===call.grant&&next.quiet===call.quiet&&next.muted===call.muted&&next.link===call.link&&next.swap===call.swap&&String(next.keys)===String(call.keys)
 call=next
 qualityMark()
 if(!call.torch)torchOff()
 if(same&&!force)return
 if(video&&panel&&panel!=='keys')openPanel('')
 renderCall(video?'video':'')
}

// Исходящий. Нажатие — одна просьба движку; экран набора встанет по его «calling».
let pendingDial=null,dialGuard=0
function start(id,video=false){
 const p=people[id]
 if(!p)return
 if(call.id||engineCall()){notify('Вы уже в разговоре');return}
 if(perm==='denied'&&!micHave()){openPanel('permissions');return}
 if(C.route(p)==='forbidden'){notify('Этому человеку звонить нельзя');return}
 if(video&&!C.canVideo(role,p))return
 if(performance.now()<dialGuard)return
 dialGuard=performance.now()+6000
 pendingDial={id,video:!!video,source:takeContactPhoto(id)}
 if(panel)openPanel('')
 try{hooks.dial&&hooks.dial(p.key,!!video)}catch(e){pendingDial=null;dialGuard=0}
}
function onCalling(d){
 const pd=pendingDial;pendingDial=null;dialGuard=0
 const p=pd&&people[pd.id]?people[pd.id]:personByName(d.peer,'')
 if(call.id)return
 beginCall(p,'out',!!d.video,d.note?'telegram':'online')
 openPanel('');renderBase();renderCall(pd&&pd.source?'poster':'new')
 if(pd&&pd.source)dialFromProfile(pd.source)
}
// Входящий: движок называет звонящего именем и видом (star / op / drv / dev).
function personByName(name,kind){
 name=String(name||'')
 const want=kind==='star'?'star':kind==='op'||kind==='dev'?'op':kind==='drv'?'driver':''
 const hit=order.map(id=>people[id]).filter(p=>p.name===name)
 return hit.find(p=>!want||p.role===want)||hit[0]||personFor((kind||'name')+'~'+name,name)
}
function callerOf(d){
 const p=personByName(d.peer,d.kind)
 if(!p.allowed&&d.kind){p.role=d.kind==='star'?'star':d.kind==='drv'?'driver':'op';p.tablet=d.kind==='dev'}
 return p
}
function onRing(d){
 // В приложении входящий показывает система — и поверх замка, и поверх нас. Второй экран ни к чему.
 if(call.id||NATIVE)return
 beginCall(callerOf(d),'in',!!d.video,null)
 ringStart=performance.now()
 openPanel('');renderCall('new')
}
function accept(){
 if(call.phase!=='ring')return
 const settle=awaitConnection()
 call={...call,phase:'joining'}
 lockscreen=false;openPanel('');renderCall();settle?.();haptic('success')
 try{hooks.accept&&hooks.accept()}catch(e){}
 reconcile()
}
let lastReply=''
// Отклонить — одно прежнее действие, со словом или без. Слово приписывается итогу,
// только если его было кому передать (связь с сервером открыта).
function decline(text){
 if(call.phase!=='ring')return
 const c=engine(),open=!!(c&&c.ws&&c.ws.readyState===1)
 lastReply=text&&open?'Ответ · '+text:''
 try{hooks.reject&&hooks.reject(text||'')}catch(e){}
 if(call.id&&!engineCall())finish('declined',lastReply)
}
function hangup(){
 if(!call.id)return
 const was=live()
 try{hooks.hangup&&hooks.hangup()}catch(e){}
 if(call.id&&!engineCall())finish(was?'finished':'cancelled')
}
function onTalking(){
 // Ответили на системном экране: у страницы звонок начинается сразу с разговора.
 const taken=NATIVE&&!call.id?engineCall():null
 if(taken){beginCall(callerOf(taken),taken.dir==='out'?'out':'in',!!taken.video,null);openPanel('');renderBase()}
 if(!call.id||live())return
 const before=!taken&&call.dir==='out'?rememberDialControls():null
 if(call.phase==='ring')openPanel('')
 factsFromEngine()
 // Кому можно включать камеру водителя, сервер скажет отдельным пакетом сразу следом.
 E.muted=false;E.canGrant=false;E.gave=false
 // Страницу могли разбудить посреди разговора: время идёт от ответа, а не от пробуждения.
 const ec=engineCall()
 call={...call,phase:'live',connectedAt:ec&&ec.since||Date.now(),muted:false}
 syncCall(true)
 connectControls(before)
 if(taken)animate($('.full'),[{opacity:0,transform:'translateY(12px) scale(.972)'},{opacity:1,transform:'none'}],340)
 tickOn()
}
// Конец звонка: итог из пакета на месте экрана вызова. Журнал пришлёт сервер, тон сыграл движок.
// От звонка остаётся только то, что нужно показать: человек, причина, длительность и
// последнее состояние сферы — она дорисовывает тот же рисунок и затихает.
function summaryOf(p,type,time,reply){
 const same=call.id&&resonance.id===call.id
 return {p,reason:type,time,reply,auto:!reduce.matches&&['finished','declined','cancelled'].includes(type),
  started:performance.now(),last:same?resonance.t:null,energy:same?resonance.energy:.45,mix:call.phase==='ring'?1:0}
}
function finish(type,reply=''){
 if(!call.id)return
 const p=call.peer,duration=live()?Math.max(1,Math.floor((Date.now()-call.connectedAt)/1000)):0
 const hidden=call.mini,summary=summaryOf(p,type,duration?clock(duration):'',reply)
 cancelPending();haptic('light');tickOff();torchOn=false;torchStep=0
 call=C.blank();resetFacts();lastReply='';pendingDial=null;dialGuard=0
 setStream(vLocal,null);setStream(vPeer,null)
 openPanel('')
 // Свёрнутый звонок кончается без захвата страницы: окно и полоса уходят, итог — строкой.
 if(hidden){renderBase();renderCall();notify(p.name+' · '+reason[type]);return}
 endState=summary
 renderBase();renderCall('settle')
}
// Звонок снят без итога: входящий, который отменили или сняли на другом устройстве.
function dropCall(){
 if(!call.id)return
 cancelPending();tickOff();torchOn=false;torchStep=0
 call=C.blank();resetFacts();lastReply=''
 setStream(vLocal,null);setStream(vPeer,null)
 openPanel('');renderBase();renderCall()
}
// «Готово», автовозврат и «назад»: итог уходит своим слоем за 215 мс, под ним — раздел,
// где человек был; список, фильтр и поиск не трогаются.
function closeEnd(){
 if(!endState)return
 const layer=box.firstElementChild
 endState=null;clearTimeout(autoTimer)
 if(layer&&!reduce.matches){
  const b=box.getBoundingClientRect(),a=stage.getBoundingClientRect()
  layer.inert=true;layer.setAttribute('aria-hidden','true')
  layer.className='full resultExit'
  const still=layer.querySelector('.voiceArt');if(still)still.className='stillArt'
  layer.style.left=(b.left-a.left)/scale+'px'
  layer.style.zIndex='6';layer.style.pointerEvents='none'
  layer.querySelectorAll('button').forEach(k=>{k.removeAttribute('data-a');k.disabled=true})
  stage.append(layer)
  const gone=()=>{layer.remove();coverSync()}
  const exit=animate(layer,[{opacity:1,transform:'none'},{opacity:0,transform:'scale(.975) translateY(8px)'}],215)
  if(exit)exit.finished.then(gone,gone);else gone()
 }
 renderCall()
}
function onEnded(d){
 const why=String(d&&d.why||''),say=String(d&&d.say||'')
 if(!call.id){pendingDial=null;dialGuard=0;return}
 const ringing=call.phase==='ring',on=live()
 if(why==='declined'){finish('declined',lastReply);return}
 if(ringing||why==='cancel'){dropCall();return}
 if(why==='hangup'||why==='end')finish(on?'finished':'cancelled')
 else if(why==='no_answer')finish('timeout')
 else if(why==='rejected')finish('declined',say?'Ответ · '+say:'')
 else if(why==='cancelled')finish(on?'finished':'cancelled')
 else if(why==='link')finish('broken')
 else finish(on?'finished':'failed')
}
function onFailed(d){
 const why=String(d&&d.why||'')
 if(d&&d.keep){notify('Вы уже в разговоре');pendingDial=null;dialGuard=0;return}
 const type=why==='busy_them'?'busy':why==='offline'?'offline':why==='not_allowed'?'forbidden':'failed'
 const pd=pendingDial;pendingDial=null;dialGuard=0
 if(call.id){finish(type);return}
 const p=pd&&people[pd.id]
 if(!p){notify(reason[type]);return}
 // Набор не начался: экрана вызова не было, итог встаёт сам (или на место прежнего итога).
 const had=!!box.querySelector('.full')
 cancelPending();haptic('light')
 openPanel('');endState=summaryOf(p,type,'','')
 renderBase();renderCall('settle')
 if(!had)animate($('.full'),[{opacity:0,transform:'translateY(12px) scale(.972)'},{opacity:1,transform:'none'}],340)
}
// Экран и движок разошлись (вкладку будили, связь переподнялась) — верим движку.
function reconcile(){
 const ec=engineCall()
 if(call.id&&!ec){if(call.phase==='ring')dropCall();else finish(live()?'finished':'failed')}
}
function toggleMini(value){
 if(!call.id||call.phase==='ring')return
 openPanel('');act('mini',value)
 if(!call.torch)torchOff()
 syncContact()
 renderCall(value?'mini':'resume')
}
function camAction(){
 if(!live())return
 if(!call.grant){pulseCameraLock();return}
 errCam=false;camWant=!call.cam
 const want=camWant,id=call.id
 let wait=null
 try{wait=hooks.camera&&hooks.camera(want)}catch(e){}
 // Об отказе системы движок молчит: камеру просили, он закончил, а она не горит — не дали.
 if(want&&wait&&typeof wait.then==='function')wait.then(()=>{},()=>{}).then(()=>{
  if(call.id!==id||camWant!==true)return
  const c=engine()
  if(c&&c.camLive&&!c.camLive()){camWant=null;errCam=true;syncCall(true)}
 })
}
let camWant=null
// Камеру водителя старший и оператор включают и выключают сами — как раньше.
const driverCamNext=()=>!(E.gave&&E.rcam)
function driverCam(){
 openPanel('')
 if(!hasDriverControl()||!live())return
 const on=driverCamNext()
 E.gave=on;camPending=on&&!E.rcam
 clearTimeout(cameraTimer)
 if(camPending)cameraTimer=setTimeout(()=>{if(camPending){camPending=false;renderCall()}},12000)
 try{hooks.grantCam&&hooks.grantCam(on)}catch(e){}
 notify(on?'Включаем камеру водителя':'Камера водителя выключена')
 renderCall()
}
// Смена камеры: значок поворачивается сразу, кадр и свет меняются, когда камера и правда сменилась.
let turning=false
function flipVideoLens(){
 if(!live()||!call.cam||call.mini||turning)return
 if(panel)openPanel('')
 const lens=box.querySelector('.flipLens')
 if(!lens)return
 releaseLight(true);torchOff()
 const arrow=lens.querySelector('svg')
 for(const motion of arrow.getAnimations?.()||[])motion.cancel()
 animate(arrow,[{transform:'rotate(-180deg)'},{transform:'rotate(-65deg) scale(.83)',offset:.4},{transform:'rotate(0)'}],310,'cubic-bezier(.27,.65,.25,1)')
 turning=true
 const done=()=>{turning=false;factsFromEngine();lensApply()}
 let run
 try{run=hooks.flip&&hooks.flip()}catch(e){run=null}
 Promise.resolve(run).then(done,done)
}
function lensApply(){
 if(!live())return
 const back=E.cam&&E.facing==='environment'
 call={...call,back,torch:false,torchLevel:0,light:0}
 const local=box.querySelector('.stream[data-camera="local"]'),lens=box.querySelector('.flipLens'),light=box.querySelector('.lightKey')
 if(!E.cam||!local||!lens||!light){syncCall(true);return}
 local.classList.toggle('rear',back);local.classList.toggle('front',!back);local.classList.toggle('localRear',back)
 lens.setAttribute('aria-label',flipLabel())
 light.classList.toggle('rearKey',back)
 light.querySelector('.sun').innerHTML=icon(back?'Flashlight':'Sun',22)
 updateLight(light,0)
 const lamp=box.querySelector('.lamp')
 lamp.style.setProperty('--power',0);lamp.style.setProperty('--reach','9px')
 animate(local.firstElementChild,[{opacity:.52},{opacity:1}],185)
 animate(light.querySelector('svg'),[{opacity:.4,transform:'scale(.72)'},{opacity:1,transform:'none'}],210)
}
function warm(){
 openPanel('')
 let run
 try{run=hooks.warm&&hooks.warm()}catch(e){run=null}
 const after=()=>{permSync();if(!entry)renderBase()}
 Promise.resolve(run).then(after,after)
}

// ── телефон открыт / закрыт ─────────────────────────────────────────────────
let coverWas=''
function coverSync(){
 root.classList.toggle('closed',entry)
 const full=!!(call.id&&!call.mini||endState||stage.querySelector('.resultExit'))
 const mode=full?'call':entry?(call.id?'bar':'off'):'page'
 hostEl.dataset.mode=mode
 if(mode!==coverWas){coverWas=mode;try{hooks.cover&&hooks.cover(mode)}catch(e){}}
 paneSync()
}
function openPhone(){
 if(!entry)return
 entry=false
 permSync();geometry(true);renderBase(false);renderCall();coverSync()
 if(!reduce.matches)animate(bg,[{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],220)
}
function closePhone(){
 if(entry)return
 if(panel)openPanel('')
 resetProfileNav();profile=null;labUse=false;query=''
 entry=true;renderBase(false);coverSync()
 try{hooks.closed&&hooks.closed()}catch(e){}
}
// «Назад» телеграма и Escape: фразы ответа → лист → итог → звонок сворачивается → профиль →
// поиск → телефон. Ни один шаг не кладёт трубку и не отклоняет вызов.
function goBack(){
 if($('.inlineReplies')){toggleReplies();return true}
 if(panel){click('dismiss');return true}
 if(endState){closeEnd();return true}
 if(call.id&&!call.mini){if(call.phase!=='ring')toggleMini(true);return true}
 if(entry)return false
 if(profile!==null&&!tablet){click('back');return true}
 if(labUse||query){click('clear');return true}
 closePhone();return true
}

let draftFav=null
function click(a,el){
 let [op,x]=String(a).split(':'),id=Number(x)
 const p=people[id]
 haptic(op==='cam'&&!call.grant?'warning':'selection')
 if(op==='dismiss'||op==='doneFav'){
 if(panel==='fav'&&op==='dismiss'&&draftFav)favorites=draftFav
 draftFav=null;if(panel==='fav')renderBase();dismissPanel();return
 }
 if(op==='dial'&&call.id&&call.peer?.id===id&&call.mini){toggleMini(false);return}
 if(op==='dial'||op==='video'){start(id,op==='video');return}
 if(op==='profile'){mountProfile(id,el);return}
 if(op==='home'){closePhone();return}
 if(op==='back'){leaveProfile();return}
 if(op==='lookup'||op==='clear'){revealSearch(op==='lookup'&&!labUse);return}
 if(['contacts','recent','all','missed'].includes(op)){
   const same=op==='all'||op==='missed'
   if(!same){labUse=false;query=''}
   tab=op==='contacts'?'contacts':'recent'
   onlyMiss=op==='missed'
   profile=null
   const tabFrom=$('.dock .lens')?.getBoundingClientRect()
   const pos=$('.segments i')?.getBoundingClientRect()
   renderBase(false);const after=$('.segments i')
   if(pos&&after&&same)fly(after,pos,after.getBoundingClientRect(),false)
   moveTabs(tabFrom);jumpList()
   return
 }
 if(op==='reload'){
  problem=E.ready?'':'load';renderBase()
  try{hooks.retry&&hooks.retry()}catch(e){}
  return
 }
 if(op==='micOK'){warm();return}
 if(op==='camOK'){openPanel('');return}
 if(['fav','new','quick','more','keys','permissions','options'].includes(op)){if(op==='fav')draftFav=favorites.slice();openPanel(op,el);return}
 if(op==='star'||op==='pin'){toggleMark(id,op,el);return}
 if((op==='favpick'||op==='quickpick')&&(role!=='star'||!p||!p.allowed))return
 if(op==='favpick'){
  favorites=favorites.includes(id)?favorites.filter(k=>k!==id):[...favorites,id]
  if(panel){const y=$('.scrollchoices').scrollTop;$('.scrollchoices').innerHTML=groupList('favpick');$('.scrollchoices').scrollTop=y}
  else renderBase()
  return
 }
 if(op==='quickpick'){quick=quick===id?null:id;openPanel('');renderBase();notify(quick===null?'Быстрый вызов отключён':'Быстрый вызов · '+p.name);return}
 if(op==='again'&&endState){
  // Право, смену и отсутствие другого звонка проверяем заново — в момент нажатия.
  if(!mayRepeat(endState))return
  if(endState.auto){clearTimeout(autoTimer);endState.auto=false;box.querySelector('.returnArc')?.remove()}
  start(endState.p.id);return
 }
 if(op==='closeEnd'){closeEnd();return}
 if(!call.id)return
 switch(op){
 case 'accept':case 'slide':accept();return
 case 'decline':decline('');return
 case 'reply':toggleReplies();return
 case 'say':chooseReply(id,el);return
 case 'mini':case 'resume':toggleMini(op==='mini');return
 case 'mute':switchMicrophone();return
 case 'cam':case 'retryCam':camAction();return
 case 'driver':driverCam();return
 case 'route':
  if(headset){if($('.deck.routing'))collapseOutputs();else expandOutputs(!!el?.matches(':focus-visible'))}
  else{engineRoute(routeName==='Телефон'?'Динамик':'Телефон');updateOutputButton();glideControl('route')}
  return
 case 'choose':pickOutput(x);return
 case 'swap':act('swap');renderCall('swap');return
 case 'flip':flipVideoLens();return
 case 'light':toggleLight();return
 case 'end':hangup();return
 }
}

;

function animate(el,list,duration=320,easing='cubic-bezier(.2,.8,.2,1)'){
 if(!el||reduce.matches||!el.animate)return
 return el.animate(list,{duration,easing})
}
function fly(el,a,b){
 if(!el||!a||!b.width||!a.width)return
 let dx=(a.x-b.x+(a.width-b.width)/2)/scale,dy=(a.y-b.y+(a.height-b.height)/2)/scale
 animate(el,[{transform:`translate(${dx}px,${dy}px) scale(${a.width/b.width},${a.height/b.height})`,borderRadius:'30px'},{transform:'none'}],405,'cubic-bezier(.24,.86,.21,1)')
}

let raf=0,meterVisible=true
// Reuse fixed trigonometry. Only phases and energy vary on a frame.
const N=96,tau=2*Math.PI,table=new Float32Array((N+1)*8)
for(let i=0;i<=N;i++){
 let k=i*8,t=i*tau/N
 table[k]=Math.cos(t);table[k+1]=Math.sin(t)
 table[k+2]=Math.cos(4*t);table[k+3]=Math.sin(4*t)
 table[k+4]=Math.cos(3*t);table[k+5]=Math.sin(3*t)
 table[k+6]=Math.cos(9*t);table[k+7]=Math.sin(9*t)
}
const contourColors=Array.from({length:18},(_,j)=>'rgba(246,195,120,'+(.085+(1-j/17)*.244)+')')
const resonance={id:null,energy:0,join:0}
function drawMeter(){
 cancelAnimationFrame(raf);raf=0
 const el=$('.voiceArt,.miniArt')
 if(!el||document.hidden||!meterVisible||root.querySelector('dialog[open]'))return
 const ctx=el.getContext('2d')
 if(!ctx)return
 const resting=endState
 if(resting)resting.started??=performance.now()
 const small=el.classList.contains('miniArt'),W=el.clientWidth,H=el.clientHeight
 if(!W||!H)return
 const dpr=Math.min(small?1.5:1.75,window.devicePixelRatio||1)
 const px=Math.round(W*dpr),py=Math.round(H*dpr)
 if(el.width!==px||el.height!==py){el.width=px;el.height=py}
 ctx.setTransform(dpr,0,0,dpr,px/2,py/2)
 const r=small?0:$('.portrait .avatar').offsetWidth*.5
 const halo=small?$('.audioWindow .halo'):null
 const aPath=small?null:new Path2D()
 if(aPath)for(let i=0;i<128;i++){
 const a=i*tau/128,dist=r*1.633,h=1.6+(1+Math.sin(i*2.7))*1.42
 aPath.moveTo(Math.cos(a)*dist,Math.sin(a)*dist);aPath.lineTo(Math.cos(a)*(dist+h),Math.sin(a)*(dist+h))
 }
 const incoming=call.phase==='ring'
 const tone=activeTone(),wave=shapes[tone.id]
 if(resonance.id!==call.id){resonance.id=call.id;resonance.energy=0;resonance.join=0}
 const joining=call.phase==='joining'&&resonance.join>0
 const gloss=ctx.createLinearGradient(-r*1.6,-r*1.5,r*1.55,r*1.7)
 gloss.addColorStop(0,'#ba8264');gloss.addColorStop(.24,'#ffe9b8');gloss.addColorStop(.47,'#d9965d')
 gloss.addColorStop(.66,'#ffecbd');gloss.addColorStop(1,'#c08591')
 let last=-100,energy=resonance.energy
 const pause=reduce.matches||panel==='keys'||panel==='tones'||(live()&&(call.link==='lost'||(call.muted&&call.quiet)))
 const color=call.link==='lost'?'#9b3949':!live()?'#4c4e5e':'#14674e'
 function frame(ts){
 if(!el.isConnected||document.hidden||!meterVisible)return
 const u=resting?(reduce.matches?1:Math.max(0,Math.min(1,(ts-resting.started)/720))):0
 if(!pause&&u<1)raf=requestAnimationFrame(frame)
 const delta=ts-last
 if(delta<(resting?32:15)&&u<1)return
 const stepRatio=last<0?1:Math.min(1.6,delta/33.333)
 last=ts
 let t=resting?(resting.last??resting.started*.001)+.36*(1-(1-u)**2):ts*.001
 resonance.t=t
 const talking=live()&&call.link!=='lost'
 const [mine,peer]=voiceLevels(talking,t)
 const cycle=Math.max(0,ts-ringStart)%3000
 const step=incoming?cycle/tone.ms*wave.length:0
 const index=step|0,fraction=step-index
 const env=incoming&&step<wave.length?((wave[index]||0)*(1-fraction)+(wave[index+1]||0)*fraction)/92:0
 const mix=resting?(resting.mix||0)*(1-u)**2:reduce.matches?(incoming?1:0):incoming?1:joining?Math.max(0,1-(ts-resonance.join)/540):0
 const goal=live()?Math.max(peer,mine*.72):incoming?.075+env*.925:joining?.12:(.5+.5*Math.sin(t*3))
 const blend=goal>energy?.58:incoming?.14:.19
 energy+=(goal-energy)*(1-Math.pow(1-blend,stepRatio))
 if(resting)energy=.14+((resting.energy??.64)-.14)*(1-u)**3
 if(reduce.matches&&incoming)energy=.49
 resonance.energy=energy
 ctx.clearRect(-W/2-1,-H/2-1,W+2,H+2)
 if(small){
 if(halo)halo.style.transform='scale('+(1+.125*energy)+')'
 for(let layer=0;layer<3;layer++){
 const amp=1.3+energy*3.5
 ctx.beginPath();ctx.moveTo(-W/2,-H/2)
 for(let i=0;i<=66;i++){
 const x=i/66,y=amp*(Math.sin(t*2.9+x*8+layer*2)*.74+Math.cos(x*13-t*2+layer)*.39)+mine*Math.sin(t*6+x*11)*2+peer*Math.sin(x*20-t*6+layer*.6)*1.3
 ctx.lineTo((x-.5)*W,y+(2-layer)*2.1-1)
 }
 ctx.lineTo(W/2,-H/2);ctx.closePath();ctx.globalAlpha=[.25,.45,1][layer];ctx.fillStyle=color;ctx.fill()
 }
 ctx.globalAlpha=1;return
 }
 if(mix>0){
   // Glass-like interference at the rim. Coordinates reuse the unit-circle table.
   ctx.strokeStyle=gloss
   const extent=Math.min(2.25,Math.min(W,H)/r*.48)
   for(let j=0;j<16;j++){
     let u=j/15,phase=t*1.7+u*4.3
     let a=Math.sin(phase),b=Math.cos(phase),c=Math.sin(t*.86-u*2.7),d=Math.cos(t*.86-u*2.7)
     const vib=energy*(.07+.037*Math.cos(23*t+u*2)),shell=1.48+u*.36+energy*.124
     ctx.beginPath()
     for(let k=0;k<table.length;k+=8){
       const r0=shell+(.126+vib)*(table[k+4]*a+table[k+5]*b)+(.098+.26*vib)*(table[k+2]*c-table[k+3]*d)
       const dist=r*(1.15+(Math.min(2.24,r0)-1.15)*(extent-1.15)/1.10)
       ctx.lineTo(table[k]*dist,table[k+1]*dist)
     }
     ctx.closePath();ctx.lineWidth=j%7===0?1:.69;ctx.globalAlpha=(.135+.15*energy+.09*Math.sin(u*Math.PI))*mix;ctx.stroke()
   }
   ctx.globalAlpha=1
 }
 const a=.028+energy*.105,b=.048+energy*.072
 for(let j=0;j<18;j++){
 let q=j/17,m=t*1.25+q*3.2,n=-t*.85-q*4,o=-q*3+t*1.1
 const a1=a*Math.sin(m),a2=a*Math.cos(m),b1=b*Math.sin(n),b2=b*Math.cos(n),c1=.022*Math.cos(o),c2=-.022*Math.sin(o),s=1.09+.42*q
 ctx.beginPath()
 for(let k=0;k<table.length;k+=8){
 const rad=r*(s+table[k+2]*a1+table[k+3]*a2+table[k+4]*b1+table[k+5]*b2+table[k+6]*c1+table[k+7]*c2)
 ctx.lineTo(table[k]*rad,table[k+1]*rad)
 }
 ctx.closePath();ctx.lineWidth=j%8===0?1.1:.68
 if(mix<1){ctx.strokeStyle=contourColors[j];ctx.globalAlpha=1-mix;ctx.stroke()}
 if(mix>0){ctx.strokeStyle=gloss;ctx.globalAlpha=(.36-.18*q+.12*energy)*mix;ctx.stroke()}
 }
 ctx.strokeStyle='#e3b985';ctx.globalAlpha=.16+.18*energy+.22*mix;ctx.lineWidth=.85;ctx.stroke(aPath);ctx.globalAlpha=1
 }
 frame(performance.now())
}
if('IntersectionObserver' in window)new IntersectionObserver(items=>{
 const v=items.at(-1)?.isIntersecting
 if(v!==meterVisible){meterVisible=v;drawMeter()}
}).observe(stage)
function applyMotionSetting(event){
 reduce.matches=event.matches
 if(reduce.matches){
   for(const a of dev.getAnimations({subtree:true})){
     if(a.effect?.getTiming().iterations===Infinity)continue
     try{a.finish()}catch{}
   }
 }
 drawMeter()
}
if(motionQuery.addEventListener)motionQuery.addEventListener('change',applyMotionSetting)
else motionQuery.addListener?.(applyMotionSetting)

let gesture=null
root.addEventListener('pointerdown',e=>{
 if(e.button!==0||!e.isPrimary||gesture&&gesture.id!==e.pointerId&&gesture.el?.isConnected)return
 let src=e.target.closest('button'),el=e.target.closest('.floatpip,.tinyvideo,.grab'),kind=el?el.classList.contains('grab')?'answer':'pip':!src&&e.target.closest('.full:not(.finished)')&&call.phase!=='ring'?'fold':e.target.closest('.detail')&&!tablet&&e.clientX-bg.getBoundingClientRect().left<30?'back':null
 if(kind==='fold')el=e.target.closest('.full')
 if(kind==='back'){if(src||profileClosing)kind=null;else el=e.target.closest('.detail')}
 if(src?.matches('.lightKey')){kind='light';el=src}
 const simple=e.target.closest('.keyslayer')
 if(simple&&!e.target.closest('input')){
   kind='closeGlass'
   el=e.target.closest('.sheet,.scrim')
 }
 const group=src?.closest('.dock,.segments')
 if(group){el=src;kind='tab'}
 if(!kind&&!src)return
 gesture={x:e.clientX,y:e.clientY,id:e.pointerId,el,kind,src}
 if(kind==='back'){gesture.rail=$('.rail');gesture.width=el.offsetWidth;gesture.began=performance.now()}
 if(kind==='answer'){
   el.getAnimations().filter(a=>!a.animationName).forEach(a=>a.cancel())
   gesture.track=el.parentElement;gesture.run=Math.max(1,gesture.track.clientWidth-el.offsetWidth-el.offsetLeft*2)
   gesture.track.classList.add('engaged')
 }
 if(kind==='light')grabLight(gesture)
 if(group){
   const lens=group.querySelector('i'),b=group.getBoundingClientRect()
   const points=Array.from(group.querySelectorAll('button'),v=>v.getBoundingClientRect()).map(r=>r.x+r.width/2)
   gesture.slide={group,lens,b,points,at:group.querySelector('button').classList.contains('chosen')?0:1}
 }
 if(el)el.setPointerCapture(e.pointerId)
 if(src&&(src.classList.contains('person')||src.classList.contains('dialnow'))&&role==='star'&&src.dataset.a.startsWith('dial:')){
 holdTimer=setTimeout(()=>{if(!gesture)return;gesture=null;quietUntil=performance.now()+700;haptic('medium')
 if(src.classList.contains('dialnow'))openPanel('quick',src)
 else{
   const id=+src.dataset.a.split(':')[1]
   if(C.canVideo(role,people[id]))start(id,true)
   else if(quick===id)openPanel('quick',src)
   else mountProfile(id,src)
   remember()
 }},500)
 }
})
root.addEventListener('pointermove',e=>{
 const g=gesture
 if(!g||e.pointerId!==g.id)return
 let dx=(e.clientX-g.x)/scale,dy=(e.clientY-g.y)/scale
 if(Math.hypot(dx,dy)>7)clearTimeout(holdTimer)
 if(!g.kind)return
 if(g.kind==='back'){if(g.drag||dx>Math.abs(dy))slideContact(g,dx);return}
 if(g.kind==='light'){moveLight(g,dy);return}
 if(g.kind==='closeGlass'&&!reduce.matches&&$('.sheet')&&dy>0){
   $('.sheet').style.translate='0 '+Math.min(38,dy*.35)+'px'
 }
 if(g.kind==='tab'&&Math.abs(dx)>5&&Math.abs(dx)>Math.abs(dy)){
   const {lens,b,at,points}=g.slide
   const value=Math.max(0,Math.min(1,(e.clientX-points[0])/(points[1]-points[0])))
   g.drag=true
   if(!reduce.matches){
     lens.getAnimations().forEach(a=>a.cancel())
     lens.style.transform='translateX('+((value-at)*(points[1]-points[0])/scale)+'px) scale(1.055,1.02)'
   }
 }
 if(g.kind==='answer'){
   previewSlide(g,dx)
 }
 if(g.kind==='pip'){
   g.el.style.transform='translate('+dx+'px,'+dy+'px)'
 }
 if(g.kind==='fold'&&dy>4&&$('.full'))$('.full').style.transform='translateY('+Math.min(135,dy*.64)+'px) scale('+(1-Math.min(.12,dy/1200))+')'
})
function previewSlide(g,dx){
 if(!g.el?.isConnected)return
 const prev=g.ratio||0
 g.ratio=Math.max(0,Math.min(dx/g.run,1))
 if(g.ratio>.72&&prev<=.72)haptic('selection')
 g.el.style.transform='translateX('+g.ratio*g.run+'px)'
 g.track.style.setProperty('--swipe',g.ratio)
 g.el.previousElementSibling.style.opacity=Math.max(0,1-g.ratio*2.35)
}
function release(e){
 clearTimeout(holdTimer)
 const g=gesture;if(!g||g.id!==e.pointerId)return;gesture=null;if(!g.kind||!g.el?.isConnected)return
 const cancel=e.type==='pointercancel',dx=(e.clientX-g.x)/scale,dy=(e.clientY-g.y)/scale
 const moved=Math.abs(dx)+Math.abs(dy)>7
 if(g.kind==='light'){
   clearTimeout(lightHold)
   if(g.tracking&&!cancel&&g.el?.isConnected)moveLight(g,dy)
   if(g.tracking||cancel){
     g.el.suppressUntil=performance.now()+360
     if(g.el.isConnected)releaseLight(cancel)
   }
   return
 }
 if(g.kind==='closeGlass'){
   const wrap=$('.sheet')
   if(!g.el?.isConnected||!wrap)return
   const old=wrap.style.translate
   wrap.style.translate=''
   if(!cancel&&dy>40&&dy>Math.abs(dx)){
     quietUntil=performance.now()+180
     if(old)animate(wrap,[{translate:old},{translate:'0 0'}],panel==='keys'?285:155)
     dismissPanel()
   }else if(old)animate(wrap,[{translate:old},{translate:'0 0'}],190)
   return
 }
 if(g.kind==='tab'){
   if(!g.drag||!g.el.isConnected)return
   const {group,lens,b,at,points}=g.slide
   const next=cancel||Math.abs(dy)>44?at:+(e.clientX>(points[0]+points[1])/2)
   quietUntil=performance.now()+140
   if(at===next){const t=lens.style.transform;lens.style.transform='';if(t)animate(lens,[{transform:t},{transform:'none'}],230)}
   else {const button=group.querySelectorAll('button')[next];click(button.dataset.a,button);remember()}
   return
 }
 if(moved||cancel)quietUntil=performance.now()+230
 if(g.kind==='answer'){
 if(!g.el.isConnected)return
 if(!cancel)previewSlide(g,dx)
 g.track.classList.remove('engaged')
 if(g.ratio>.72&&!cancel&&Math.abs(dy)<g.run*.58){accept();remember()}
 else {
  const pos=g.el.style.transform
  g.el.style.transform='';g.el.previousElementSibling.style.opacity=1
  g.track.style.setProperty('--swipe',0)
  if(g.ratio)animate(g.el,[{transform:pos},{transform:'none'}],275)
 }
 }else if(g.kind==='pip'){
 const b=g.el.getBoundingClientRect(),r=g.el.parentElement.getBoundingClientRect()
 const loc=(b.top+b.height/2<r.top+r.height/2?'t':'b')+(b.left+b.width/2<r.left+r.width/2?'l':'r')
 if(!cancel&&moved){if(g.el.classList.contains('tinyvideo'))pipCorner=loc;else corner=loc}
 g.el.style.transform='';g.el.className=g.el.className.replace(/ (tr|tl|br|bl)$/,' '+(g.el.classList.contains('tinyvideo')?pipCorner:corner))
 if(moved)fly(g.el,b,g.el.getBoundingClientRect())
 }else if(g.kind==='fold'){
 const f=$('.full')
 if(!f)return
 if(!cancel&&dy>72&&dy>Math.abs(dx))toggleMini(true)
 else{animate(f,[{transform:f.style.transform||'none'},{transform:'none'}],220);f.style.transform=''}
 }else if(g.kind==='back')finishContactSwipe(g,dx,dy,cancel)
}
root.addEventListener('pointerup',release)
root.addEventListener('pointercancel',release)
let refreshMode=()=>{}


;
// ── размеры: на месте рамки телефона из эталона ───────────────────────────────────
// Вид занимает доступную область: сверху полоса отступа телеграма (её высоту страница
// уже считает — --safe-top), ниже — сцена пакета в режиме hosted.
const probe=$('.ctprobe')
let geoWait=0
function geometry(quiet){
 const w=stage.clientWidth||window.innerWidth,h=stage.clientHeight||window.innerHeight
 // Две колонки — рабочее место оператора, пока обе помещаются (правило эталона: от 700 px
 // ширины и 515 px высоты всей области). Роль от ширины не зависит; страница может решить сама.
 const W=dev.clientWidth||window.innerWidth,H=dev.clientHeight||window.innerHeight
 let wide=role==='op'&&W>=700&&(H>=515||tablet!==0)
 try{if(opts.wide)wide=!!opts.wide(W,H)}catch(e){}
 const next=wide?(w>=h?1:2):0,changed=next!==tablet
 if(changed){
  if(next&&profile!==null){selection=profile;resetProfileNav();profile=null}
  tablet=next
 }
 if(tablet&&!(people[selection]&&people[selection].allowed))selection=order.length?order[0]:-1
 dev.className='device '+(tablet?'tablet ':'')+'hosted '+(h<708?'short ':'')+(w<370?'narrow ':'')+(probe.offsetHeight>=40?'chrome ':'')
 dev.classList.toggle('incall',!!(call.id||endState)&&!call.mini)
 if(quiet===true)return
 if(changed){renderBase();renderCall()}
 else drawMeter()
}
function geometrySoon(){cancelAnimationFrame(geoWait);geoWait=requestAnimationFrame(()=>geometry())}

// ── данные пришли или обновились ────────────────────────────────────────────
// Список перерисовывается на месте: поле поиска, прокрутка и открытый профиль остаются.
function refreshData(){
 if(tablet&&!(people[selection]&&people[selection].allowed))selection=order.length?order[0]:-1
 badgeSoon()
 if(entry)return
 if(!$('.rail')||!$('.feed')||tablet){renderBase();return}
 const pins=$('.pins,.priority'),fresh=priority()
 if(!!pins!==!!fresh){renderBase();return}
 const y=$('.feed').scrollTop
 showList();$('.feed').scrollTop=y
 if(pins){
  const row=$('.favrow'),left=row?.scrollLeft||0
  pins.outerHTML=fresh
  if($('.favrow'))$('.favrow').scrollLeft=left
  if(query)$('.pins,.priority').hidden=true
 }
 const n=C.unread(rows,seen).length,first=$('.dock button')
 if(first){
  const b=first.querySelector('.badge')
  if(n&&b)b.textContent=n
  else if(n)first.insertAdjacentHTML('beforeend','<b class="badge">'+n+'</b>')
  else if(b)b.remove()
 }
 const page=$('.detail')
 if(page&&!profileClosing){
  const id=Number(page.dataset.contact),p=people[id]
  if(p){
   syncContact()
   const line=page.querySelector('.contactTimeline')
   if(line)line.innerHTML='<h3>История звонков</h3>'+contactLog(id)
   const pres=page.querySelector('.presence'),way=C.route(p)
   if(pres){pres.className='presence '+way;pres.textContent=({online:'В сети',native:'Доступен',telegram:'Через Telegram',offline:'Не в сети',forbidden:'Недоступен'})[way]}
  }
 }
 markRead()
}

// ── события движка ──────────────────────────────────────────────────────────
let outageTimer=0
function onEvent(t,d){
 d=d||{}
 const CALL=engine()
 switch(t){
 case 'ready':
  clearTimeout(outageTimer);E.ready=true
  if(problem!=='pick')problem=''
  syncRoster(CALL&&CALL.roster);syncRecent(CALL&&CALL.recent);loadMarks();permSync()
  if(!entry)renderBase()
  badgeSoon();reconcile();return
 case 'roster':syncRoster(CALL&&CALL.roster);loadMarks();refreshData();return
 case 'recent':syncRecent(CALL&&CALL.recent);refreshData();return
 case 'mic':if(d.ok!==false){perm='';if(!entry&&$('.perm'))renderBase()}return
 case 'nomic':
  pendingDial=null;dialGuard=0
  if(d.why==='NotAllowedError'){perm='denied';notify('Нет доступа к микрофону')}
  else notify('Микрофон недоступен')
  if(!entry)renderBase()
  return
 case 'denied':E.ready=false;problem='error';if(!entry)renderBase();return
 case 'offline':
  // Короткий обрыв связи с сервером список не трогает: движок переподключается сам.
  clearTimeout(outageTimer)
  outageTimer=setTimeout(()=>{const c=engine();if(c&&c.ws&&c.ws.readyState===1)return
   E.ready=false;if(problem!=='pick'&&problem!=='error')problem='outage';if(!entry)renderBase()},4000)
  return
 case 'ring':onRing(d);return
 case 'calling':onCalling(d);return
 case 'talking':onTalking();return
 case 'ended':onEnded(d);return
 case 'failed':onFailed(d);return
 case 'safety':E.safe=Array.isArray(d.emoji)?d.emoji:null;syncCall();return
 case 'quality':E.quality=d.quality||'';syncCall();return
 case 'rejoining':E.rejoin=!!d.on;if(E.rejoin)E.safe=null;syncCall();return
 case 'remotemic':E.rmic=!!d.on;syncCall();if(live())haptic('light');return
 case 'muted':E.muted=!!d.on;syncCall();return
 case 'route':syncRoute(d);return
 case 'remotecam':
  E.rcam=!!d.on
  if(NATIVE)E.rvideo=E.rcam
  if(E.rcam&&camPending){camPending=false;clearTimeout(cameraTimer)}
  syncCall();return
 case 'stream':
  if(d.kind==='video'&&d.stream){
   // Кадру — только картинка: голос собеседника играет сам движок, и второй раз он не нужен.
   let only=null
   try{only=new MediaStream(d.stream.getVideoTracks())}catch(e){}
   E.rvideo=!!only;setStream(vPeer,only);syncCall()
  }
  return
 case 'cam':{
  const was=E.cam
  E.cam=!!d.on
  if(d.facing)E.facing=d.facing==='environment'?'environment':'user'
  if(d.on&&d.stream)setStream(vLocal,d.stream)
  if(!d.on)setStream(vLocal,null)
  if(camWant===true&&!d.on&&!was&&!turning)errCam=true
  if(d.on)errCam=false
  camWant=null
  if(turning)return
  syncCall(errCam);return
 }
 case 'camallow':
  if(d.need){syncCall();pulseCameraLock();return}
  if(d.denied){E.cam=false;errCam=true;camWant=null;setStream(vLocal,null);syncCall(true);return}
  // Как и раньше: grant — можно ли мне включать камеру водителя; on — последнее слово о камере.
  E.canGrant=!!d.grant;E.gave=!!d.on
  if(!d.own){
   const had=camSaid===null?camFree():camSaid
   camSaid=!!d.on
   E.camOk=!!d.on;E.camKnown=true
   if(!d.on)E.cam=!!(CALL&&CALL.camLive&&CALL.camLive())
   syncCall(true)
   // Водителю: камеру включили за него — прежние слова; просто разрешили — замок уходит
   // с кнопки без надписи; выключили — прежние слова.
   if(live()&&role==='driver'){
    const who=call.peer.role==='star'?'Старший':'Оператор'
    if(d.on&&d.force){haptic('medium');notify(who+' включил вашу камеру')}
    else if(d.on&&!had)glideControl('cam')
    else if(!d.on&&had){haptic('light');notify(who+' выключил вашу камеру')}
   }
   return
  }
  syncCall(true)
  return
 case 'novideo':
  E.cam=false;E.rcam=false;E.rvideo=false;E.rejoin=false
  setStream(vLocal,null);setStream(vPeer,null)
  if(call.id){call={...call,requested:false};syncCall(true)}
  return
 }
}

// ── счётчик времени разговора ───────────────────────────────────────────────
let tickId=0
function tickOn(){
 tickOff()
 tickId=setInterval(()=>{
  if(!live()){tickOff();return}
  if(document.hidden)return
  for(let n of $$('.count'))n.textContent=timer()
 },500)
}
function tickOff(){clearInterval(tickId);tickId=0}

// ── нажатия и ввод: на месте ui/start.js пакета ───────────────────────────────
root.addEventListener('click',e=>{
 const el=e.target.closest('[data-a]')
 if(!el&&e.target.closest('.system')&&call.id&&call.mini){toggleMini(false);return}
 // Касание мимо раскрытых фраз сворачивает ряд; трубку и слайд оно не трогает.
 if(!el&&e.target.closest('.full.ring')&&!e.target.closest('.inlineReplies,.slider')&&$('.inlineReplies')){toggleReplies();return}
 if(!el||!root.contains(el)||e.detail&&performance.now()<quietUntil)return
 if(e.detail&&el.closest('.feed')&&$('.dock')?.contains(shadow.elementFromPoint(e.clientX,e.clientY)))return
 if(el.dataset.a==='slide'&&e.detail){notify('Проведите вправо для ответа');return}
 if(el.matches('.lightKey')&&performance.now()<(el.suppressUntil||0))return
 click(el.dataset.a,el);remember()
})
root.addEventListener('input',e=>{
 if(e.target.type!=='search')return
 query=e.target.value;showList();jumpList(false)
 const pins=$('.pins,.priority')
 if(pins)pins.hidden=!!query
 $('.feed').scrollTop=0;markRead()
})
root.addEventListener('keydown',e=>{
 if(e.key==='Enter'&&e.target.matches&&e.target.matches('input[type=search]'))e.target.blur()
})
document.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||e.defaultPrevented||!hostEl.isConnected||hostEl.dataset.mode==='off'||hostEl.dataset.mode==='bar')return
 if(goBack())e.preventDefault()
})
document.addEventListener('visibilitychange',()=>{drawMeter();markRead();if(!document.hidden)reconcile()})
window.addEventListener('resize',geometrySoon)
if('ResizeObserver' in window)new ResizeObserver(geometrySoon).observe(dev)
geometry(true);renderBase(false);renderCall();coverSync()
{
 // Движок мог подняться раньше вида: берём то, что у него уже есть.
 const c=engine()
 if(c&&(c.me||(c.roster&&c.roster.length))){onEvent('ready',{});if(c.call){
  if(c.call.dir==='in')onRing(c.call);else onCalling(c.call)}}
}

return {
 el:hostEl,
 event:onEvent,
 open:openPhone,
 close:closePhone,
 back:goBack,
 isOpen:()=>!entry,
 mode:()=>hostEl.dataset.mode,
 unread:()=>C.unread(rows,seen).length,
 dial(key,video){const p=personFor(key,'');start(p.id,!!video)},
 // ── для раздела «Контакты · Звонки · Чаты» (vendor/ambar-team.js) ──
 // Журнал, контакты и избранное рисует он; здесь — те же данные и та же память устройства.
 can(key,video){const p=people[idOf.get(String(key))];return !!p&&p.allowed&&C.route(p)!=='forbidden'&&(!video||C.canVideo(role,p))},
 resume(){if(call.id&&call.mini)toggleMini(false)},
 log(){
  const fresh=new Set(C.unread(rows,seen).map(r=>r.id))
  return rows.map(r=>({key:people[r.key].key,name:people[r.key].name,sid:r.sid,ts:r.seq,dir:r.dir,result:r.result,talk:r.duration,video:r.video,fresh:fresh.has(r.id)}))
 },
 see(){for(const r of C.unread(rows,seen))seen.add(r.id)},
 favs:()=>favorites.map(id=>people[id].key),
 quick:()=>quick!=null?people[quick].key:'',
 // Отметить избранным или быстрым вызовом. false — записать нельзя: списка людей с сервера ещё нет.
 mark(kind,key,on){
  const id=idOf.get(String(key))
  if(role!=='star'||!E.ready||id==null||!people[id].allowed)return false
  if(kind==='quick')quick=on?id:null
  else favorites=on?[...favorites.filter(x=>x!==id),id]:favorites.filter(x=>x!==id)
  saveMarks()
  if(!entry)renderBase()
  return true
 },
 perm(){permSync();return perm},
 askMic(){if(perm==='denied'&&!micHave())openPanel('permissions');else warm()},
 // Что страница знает сама: оператор не выбран (pick), смена водителя закрыта (shift).
 state(s){
  s=s||{}
  if('pick' in s){const was=problem;problem=s.pick?'pick':problem==='pick'?(E.ready?'':'load'):problem;if(was!==problem&&!entry)renderBase()}
  if('shift' in s)shift=!!s.shift
  if('role' in s&&['star','op','driver'].includes(s.role)&&s.role!==role){role=s.role;loadMarks();if(!entry)renderBase()}
 },
 reset(){E.ready=false;if(problem!=='pick')problem='load';syncRoster([]);syncRecent([]);if(!entry)renderBase();badgeSoon()}
}

}
window.AmbarCallsUI={mount:mount,build:'e6b9f0513f79'};
})();
