"""모든 화면이 함께 쓰는 부품의 모양: 색의 뜻, 단추, 딱지, 숫자 카드, 고르는 단추, 표 머리.

색의 뜻(다른 뜻으로 쓰지 않는다)
  로즈 = 내신, 고른 것(관심)      네이비 = 모의고사, 합격·맞춤
  주황(warn) = 챙길 것·아직 못 한 것   초록(good) = 나아짐·마침   회색 = 끝난 것·알림
단추: .btn(기본, 흰색)  .btn.pri(그 구역에서 가장 중요한 하나)  .btn.sm(표 안)  .danger(되돌리기 어려운 일)
딱지: .tag + navy soft rose warn late good todo line off
이 글은 다른 모듈의 CSS 뒤에 붙는다. 새 화면은 여기 있는 부품을 먼저 쓴다.
"""

TOKENS = """
/* 예전 이름은 같은 색을 가리킨다: 색은 한 벌만 둔다 */
:root{--accent:var(--rose);--s1:var(--navy);--s2:var(--rose);--tag:var(--rose-soft);--tag-ink:var(--rose-ink);--up-bg:var(--navy-soft);--warn-bg:var(--warn-soft);
  --on-navy:#fff;--on-warn:#fff;--bad:#b42318}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--on-navy:#0f1420;--on-warn:#0f1420;--bad:#f39a90;color-scheme:dark}}
:root[data-theme="dark"]{--on-navy:#0f1420;--on-warn:#0f1420;--bad:#f39a90;color-scheme:dark}
"""

CSS = TOKENS + """
.btn,a.btn{font:inherit;font-size:14px;font-weight:600;line-height:1.5;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);padding:8px 14px;cursor:pointer;text-decoration:none;display:inline-block}
.btn:hover{border-color:var(--ink-2)}.btn:disabled{opacity:.55;cursor:default}
.btn.pri,a.btn.pri{background:var(--ink);border-color:var(--ink);color:var(--bg)}.btn.pri:hover{opacity:.9}
.btn.sm{font-size:13px;padding:4px 11px;border-radius:8px}
.linkbtn{color:var(--navy)}
.btn.danger,.linkbtn.danger{background:transparent;color:var(--bad);border:1px solid currentColor;border-radius:8px;padding:3px 9px;text-decoration:none;font-size:13px}
input[type=file]{font:inherit;font-size:13px;color:var(--ink-2);max-width:100%}
input[type=file]::file-selector-button{font:inherit;font-size:14px;font-weight:600;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);padding:7px 13px;margin-right:10px;cursor:pointer}

.tag{display:inline-block;font-size:12px;font-weight:600;line-height:1.45;border:1px solid transparent;border-radius:99px;padding:2px 9px;white-space:nowrap;vertical-align:middle;background:var(--sunk);color:var(--ink-2)}
.tag.navy{background:var(--navy);color:var(--on-navy)}.tag.soft{background:var(--navy-soft);color:var(--ink)}.tag.rose{background:var(--rose-soft);color:var(--rose-ink)}
.tag.warn{background:var(--warn-soft);color:var(--warn-ink)}.tag.late{background:var(--warn);color:var(--on-warn)}.tag.good{background:var(--good-soft);color:var(--ink)}
.tag.todo{background:transparent;border:1px dashed var(--warn);color:var(--warn-ink)}.tag.line{background:transparent;border-color:var(--line)}.tag.off{text-decoration:line-through;color:var(--muted)}

/* 숫자 카드: 이름(위) · 숫자 · 덧붙임 */
.apk,.ckpi,.ckpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:10px;margin:14px 0}
.apk>div,.ckpi>div{display:flex;flex-direction:column;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px;min-width:0}
.apk span,.ckpi span{order:-1;font-size:12px;font-weight:600;color:var(--muted);letter-spacing:.04em;word-break:keep-all}
.apk b,.ckpi b,.ckpis .kpi .v{font-family:"Noto Serif KR","Batang",serif;font-size:30px;line-height:1.2;font-variant-numeric:tabular-nums;margin-top:auto}
.apk b small,.ckpi b small{font-family:"Pretendard",sans-serif;font-size:14px;color:var(--muted);font-weight:500;margin-left:3px}

/* 고르는 단추(거르기·차례·학년): 어느 화면에서나 같은 모양 */
.ubar button,.uflt button,.kbar button,.uall button,.udata .chip2,.sortbar a,.bdchip,.sc .scbar button,.ufoldbar button,.gq a{font:inherit;font-size:13.5px;font-weight:600;line-height:1.5;padding:5px 13px;border:1px solid var(--line);border-radius:99px;background:var(--surface);color:var(--ink);text-decoration:none;cursor:pointer}
:is(.ubar,.uflt,.kbar,.uall,.sc .scbar) button:hover,.sortbar a:hover,.bdchip:hover,.gq a:hover,.ufoldbar button:hover{border-color:var(--ink-2)}
:is(.ubar,.uflt,.kbar,.uall,.sc .scbar) button[aria-pressed=true],.sortbar a.on,.bdchip.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}

.ng{font-size:17px;color:var(--rose)}   /* 내신 등급 숫자 */
/* 표: 머리는 바탕을 깔고 또렷하게. 등급 색 표(.mx)와 종이(.paper)는 제 모양을 쓴다 */
table:not(.mx):not(.paper table) th{background:var(--sunk);color:var(--ink-2);font-size:12.5px;font-weight:700;border-bottom:1px solid var(--line)}
table:not(.mx):not(.paper table) tr:has(td):hover>td{background-image:linear-gradient(rgba(70,100,180,.07),rgba(70,100,180,.07))}
"""
