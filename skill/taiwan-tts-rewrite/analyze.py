#!/usr/bin/env python3
"""程式化文本分析（確定性，不做語意判斷）。

做得到：詞庫最長匹配、捲舌字盤點與密度、韻母/語域/位置特徵、
風險評分（每分都有依據）、被拒 pattern 偵測。
做不到（交 LLM）：改用詞是否台灣慣用、語意是否保留、語境是否適合。
用法: python3 analyze.py "台詞"  → JSON
"""
import csv, json, pathlib, sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
from tn import detect_tn
LEX = json.loads((HERE / "lexicon.json").read_text(encoding="utf-8"))

def _load_heteronym_table():
    """異讀表（docs/heteronym-table.csv）搜尋順序：同目錄 →
    repo docs（../../docs）→ 安裝版同目錄。找不到回 ([], False)，
    不 crash；pending 只標記不改寫、不影響 verdict。"""
    candidates = [
        HERE / "heteronym-table.csv",
        HERE / ".." / ".." / "docs" / "heteronym-table.csv",
        pathlib.Path.home() / "workspace" / "custom-skills"
        / "taiwan-tts-rewrite" / "heteronym-table.csv",
    ]
    for path in candidates:
        try:
            if not path.is_file():
                continue
            with path.open(encoding="utf-8", newline="") as f:
                rows = [r for r in csv.DictReader(f)
                        if r.get("word") and r.get("status") != "same"
                        and r.get("diff_type") != "無差異"]
            return rows, True
        except (OSError, csv.Error, UnicodeDecodeError):
            continue
    return [], False

HETERONYMS, HETERONYM_TABLE_LOADED = _load_heteronym_table()

def heteronym_hits(text):
    """異讀表最長匹配命中（獨立佔位，不與詞庫 hits 互相遮蔽）。

    每筆: word/span/position、台灣與大陸注音、差異類型、替換候選、
    狀態；pending 只標記（action=mark_only、needs_listening），
    不自動改寫、不參與 verdict 判定。
    """
    out, occupied = [], [False] * len(text)
    for row in sorted(HETERONYMS, key=lambda r: -len(r["word"])):
        w, i = row["word"], 0
        while (j := text.find(w, i)) >= 0:
            if not any(occupied[j:j+len(w)]):
                for k in range(j, j+len(w)): occupied[k] = True
                sub = row.get("homophone_substitute") or None
                if sub in ("—", "-", ""): sub = None
                out.append({
                    "word": w, "span": [j, j+len(w)], "position": j,
                    "reading_tw_zhuyin": row.get("reading_tw_zhuyin"),
                    "reading_cn_zhuyin": row.get("reading_cn_zhuyin"),
                    "diff_type": row.get("diff_type"),
                    "homophone_substitute": sub,
                    "status": row.get("status"),
                    "action": "mark_only",
                    "needs_listening": row.get("status") != "verified",
                    "note": row.get("note"),
                })
            i = j + len(w)
    out.sort(key=lambda h: h["span"][0])
    return out
# 捲舌聲母字表（ㄓㄔㄕㄖ）：系統化產生，非手寫（2026-12-31 使用者指示）。
# 來源：Unicode Unihan Database（Unicode License 寬鬆授權，
# https://www.unicode.org/terms_of_use.html）kMandarin 最常用讀音聲母為
# zh/ch/sh/r（對應注音 ㄓㄔㄕㄖ），且具 kBigFive 編碼（繁體常用字範圍）；
# 只萃取字表，不提交 Unihan 原文。產生器：repo tools/gen_retro_table.py。
# 限制：kMandarin 為單一最常用讀音（中國大陸慣用），多音字次要捲舌讀音
# 不收（如單 chan、參 shen、似 shi）；兩岸讀音差異字可能誤判，詞庫裁決優先。
RETRO = set(
    "丈上丑世丞中串丳主之乍乘乳乿事二亍人什仁仇仉仍仕仗仞仩仲任伀伬伸佇住佔佘使侁侄侈侍侏侕侘侜侞侲侺俶倀倏倕倡倬值偁偅偆偌偗"
    "偛偡偢偫偵傂傇傳債傷傸傺傻傽僎僝僽儃儊儒儔儕償儭儲儳儴儵儿充兆兒兟入冉冑冗冢准凔出刃初刪刱刵制刷剎剡剩創剷剼劄劖助劭勝勢"
    "勦勷勺匙十升卓占卮卲厂厏厔厙厹叉叔受叡只召叱史吃吒吜吮吱吵吹呈呎呏呥周呻咒咡咫咮咰哂哧哨哲哳唇唦售唰唱唲唼啁啄啅商啑啜啥"
    "啻善喌喍喘喢喫喳嗄嗏嗔嗕嗜嗤嘗嘲嘽噣噬嚅嚐嚫嚵嚷嚽囀囅囆囑圌圣圳圴址坁坼垂垗垞城埏埕埩埱埴執埻堔堧場堹塍塒塚塣塵塼塽塾墀"
    "墅墆墇墋墜墠墡壖壤士壬壯壴壽失奓奢奭奼妁如妊妐妝妯妱妽姃始姌姍姝姪姺姼娕娖娠娷娼婌婑婤婥婼媃媋媜媞媰媶媷媸嫆嫜嫥嫦嫬嫸嬂"
    "嬈嬋嬗嬦嬬嬸孀孇孎孰孱孺宅守宒宙室宬宸容寊寔寘察實寨審寵射專尌少尒尚尰尸尺屍屎展屬屮山屻屾岔峏峙峷峸崇崝崢崼嵀嵊嵼嶂嶄嶸"
    "巆巉川州巢差市帙帚帤帥帨師帳常幀幓幛幝幟幢幨幬幮庄床庢庤庱庶廈廌廚廛廠式弒弛弨弰弱張彘彰彳彴彸征徜徟徥徵徹忍忏忕志忠忡忮"
    "忱怊怔怞怵怷恀恃恉恕恥恦悊悜悵惆惉惙惝惴惷惹愁愖愴慎慞慡慴慹憃憧憴懘懤懥懫懲懹懺懾戇戍戎成戠戰戳戺扇手扎扔扙扠扯扰扺扻找"
    "承抄抒抓折抮抯抶抻抽拄拆拙招拭拯拴拽拾持挃指挋挓振挻挼捉捎捚捨捵捶捼掁授掌掙掟掣掫揉插揓揕揣揨揰搊搋搌搐搘搠搥搧搽搾摐摔"
    "摘摛摭摯摲摴摵摺撋撐撜撞撤撦撰擅擉擢擩擲擳擾攄攘攙攝攡支收政敊敕敞整敶數斀斟斥斫斬斲斶斸施旃旐旓日旨旵昇昌春昭是昶晁時晊"
    "晌晒晝晟晢晨晱晸智暑暙暢暲暷曋曌曘曙曬書朊朔朕朝札朮朱朾杈杉杖束杵杶杸杻杼杽枕枘枝枳柊染柔柘柛柞柣柤查柱柴柵柷柿栓栚栠栦"
    "株栭栮栴栻桌桎桭桵梉梔梢梣梲梳梴棎棖棦棧棯棰棳棹棽椆植椎椓椥椹椽椿楂楉楖楚楨楮楺榐榕榛榨榮榯榰榵槆槊槌槎樁樄樉樔樗樝樞樟"
    "樦樧樲樴樹樼樿橁橈橍橏橕橙橤橪橾檉檚檛檡檨櫂櫍櫛櫡櫥櫧櫫櫬欃欘欶欼歂歃歙歜歠止正歭殊殖殠殤殳殶殺毚毦毧毹氄氅氈氏氚氠水氶"
    "汁汊汋汌汕汝池汥汦汭沈沉沖沙沚沝沭治沼沾泏泜注泩洏洙洱洲洳洷浙浞浺浾涉涗涮涻涿淍淐淑淔淛深淳淽渃渚渣渻湁湛湜湞湤湦湷湹準"
    "溗溠溡溮溶溼溽滀滁滍滯滲滻漅漘漡漦漱漲漳漺潤潧潪潬潮潲潸潺潻澂澄澈澍澨澶濁濋濕濡濯瀄瀋瀍瀜瀦瀺瀼灀灂灄灗灛灟灼炂炊炒炙炡"
    "炤炷炸烒烝烢烿焂焋焣焯然焺煁煄煔煘煞煠煣照煮煽熔熟熱熵熾燀燃燊燒燭燸燽爃爇爍爙爞爪爭爽爾牊牚牣牲犆犉犓犨狀狆狌狣狦狨狩狾"
    "猀猖猘猙猞猭獅獉獐獑獡獸獽玔玿珃珅珊珍珘珠珥珫珵珿琖琛琡琤琩瑏瑑瑒瑞瑢瑧瑵瑹瑼璋瓀瓡瓤瓻甀甃甄甚生甡產甥甩申甽畛畜畤畬畷"
    "疀疇疏疐疝疢疰疹疻痁痄症痔痣痧痴痸瘃瘈瘛瘡瘥瘦瘳瘴瘵癙癡癥皺皻皽盄盅盛盞盩直省眐眒眕眚眝真眧眨眵眹眾睄睒睜睡睭睿瞅瞋瞕瞚"
    "瞝瞠瞫瞬瞻矗矚矢知矧石矺砂砓砟砦砧砫砷硃硨硩硰硾碀碡碩碪碴磔磚磛磢磣磭礎礝礩礵示礽社祉祌祏祑祗祝神祡祩祳禎禔禚禛禪禳禸秅"
    "种秖秤秩秪秫秷稅程稍稔稕稙稚稠種稱稹穛穰穱穿窀窄窋窒窗窲竀站章竹竺笁笊笘笙笞筎筑筮筲箎箏箑箚箠箬箴箸箾篆築篘篛篜篧篨篩篪"
    "篫篹簁簅簭簻籀籈籌籗籦籸粀粈粍粘粥粻糅糬糽紁紂紉紓純紖紗紙紝紩紬紳紵紸紹紾絀絁終絑絒絨絺絼綀綝綢綧綬綴綻綽緌緛緟緻縋縐縔"
    "縝縟縥縶縿織繕繞繟繠繩繺纏纕罜罧罩罬置署罺罿羜羢羶羼翀翅翐翜翣翥翨者而耍耎耖耡耳聇聏聖聲職肇肉肕肘肜肢肫胂胄胑胗胜胝胣胵"
    "胹脀脂脣脤脭脹脽腄腍腎腏腞腧腫腸膇膗膞膣膱膳膻膼臅臣臭至致臸臻臿舂舌舍舐舒舛舜舟舡舢舯舳船艄艏艖艟艬艭芍芝芟芢芮芷芻苒苕"
    "若苫苲茁茌茙茞茬茱茶茸茹茺茿荈荋荎荏荵荿莇莊莎莐莗莘莦菖菗菙菽萇萐萶葇著葚葠葴葹蒔蒘蒢蒴蒸蒻蓁蓉蓍蓐蓫蓴蔎蔏蔗蔘蔠蔬蔯蔱"
    "蕆蕊蕘蕠蕣蕤蕱薝薯薵薷薽薾藢藷藸蘘蘵蘸處虥虪虫虱虴蚇蚋蚩蚱蚳蚺蚻蛀蛅蛇蛛蛭蛸蜀蜃蜄蜇蜍蜘蝕蝚蝡蝨蝩蝫融螤螪螫螭螲螴螽蟀蟄"
    "蟅蟑蟙蟤蟬蟲蟶蟺蟾蠂蠆蠋蠑蠕蠗蠢蠩蠾蠿衈術衝衩衫衰衶衷衹衼衽袃袑袗袟袡袲袽袾裋裎裖裝裞裟裧裮裯裳製褚褣褥褫褶褷襓襜襡襦襩"
    "襫襯襹視覘覟覢覾觢触觰觴觶觸訒訕訬設訰診註証詀詐詔試詩詫詵詶詹誅誌認誓誠說誫誰誺諂諃諄諈諍諑諔諗諟諡諯諶諸謅謆謓謘謚謪謫"
    "謶謺譂譇證譔譗識譝譧譫譸讅讋讎讒讓讖豉豎豕豖豬豸豺貙貞貯貰貳貹貾賑賒賗賙賝賞質賬賰賸賺贂贄贅贍贖赤赦赬赭赸趁超趍趎趙趠趾"
    "跓跖跚跦跩跮跱跾踀踔踟踳踵踸踹蹂蹅蹖蹠躅躇躊躑躓躔躕躟身車軔軗軟軫軴軵軸軹軾輀輈輊輋輎輒輖輚輟輮輲輴輸輾轃轈轉轍轏轛辰辱"
    "辴辿迍迠迣述追适逐這逝逞週逴遄遉遧適遫遮遲遶遾邅邇邥邵邾邿郅郕郴鄀鄃鄏鄐鄛鄟鄣鄭鄯酁酌酎酖酬酯酲醆醇醊醜醡醹釃釋重釗針釤"
    "釧釵鈂鈔鈤鈰鉆鉈鉊鉎鉏鉐鉒鉓鉥鉦鉹鉺鉽銂銃銋銍銖銣銳銴鋋鋓鋕鋠鋤鋮鋹鋿錐錘錚錞錣錩鍒鍖鍘鍣鍤鍺鍼鍾鎔鎙鎚鎩鎮鏟鏣鏿鐘鐲鑄"
    "鑆鑕鑠鑱钃長閂閃閏閘閶閷闖闡阤阮阯陎陑陝陞陟陣除陲陳陼陾隀隃障隢隹隻雉雔雙雛霅震霎霑霜鞝鞣韌韔韖韘韶順顓顫颭食飪飭飾餌餟"
    "饌饎饒饓饘饞首馲馳馵馹馽駋駎駐駗駛駤駥駪駬騁騅騆騇騥騬騭騸騺騿驏驙驟驦髯髶髽髾鬊鬒鬤鬯鬺魑魙魦鮓鮛鮞鮡鮢鮹鮿鯊鯓鯖鯙鯞鯧"
    "鰆鰇鰣鰤鱁鱄鱆鱔鱣鱨鱵鳲鳷鴆鴙鴟鴯鴸鴽鵀鵃鵨鵫鵻鵿鶉鶐鶒鶔鶞鶨鶳鶵鶸鷐鷓鷘鷙鷞鷟鸀鸇麆麈麎麝麶黍黐黜黰黵黹鼚鼠鼨鼪鼫鼭齇"
    "齋齒齔齜齝齣齪")

# 2026-12-31 試聽 pattern（風險因子，不改既有判定邏輯）：
# 句尾捲舌字被引擎邊界拉長加上捲尾音（近而），舌尖韻最甚（事/是/實…）；
# ㄢ/ㄤ 鼻韻尾捲舌字音節拉長放大捲感（長桿子）；ㄖ聲母字本身易重捲（繞/爾）。
# APICAL=舌尖韻（zhi/chi/shi/ri）、R_INITIAL=ㄖ聲母、NASAL_FINAL=捲舌聲母
# 接 (i/u)an/ang 鼻韻尾，皆同上 Unihan 來源系統化產生。
APICAL = set(
    "世之乿事仕伬使侄侈侍值偫傂傺制勢匙十卮厔只叱史吃吱呎咫哧啻喫嗜嗤噬址坁埴執塒墀墆士失奭始姪姼媞媸嬂室寔寘實尸尺屍屎峙崼市"
    "帙師幟庢庤廌式弒弛彘彳徥徵忕志忮恀恃恉恥慹懘懥懫戠戺扺扻抶拭拾持挃指揓搘摛摭摯擲擳攡支敕斥施日旨是時晊智枝枳柣柿栻桎梔植"
    "椥楖榯榰樴櫍櫛欼止歭殖氏汁池汥汦沚治泜洷淔淽湁湜湤溡溮溼滍滯漦澨濕瀄炙烒熾犆狾猘獅瓡瓻畤疐疻痔痣痴痸瘈瘛癡直眵瞝矢知石礩"
    "示祉祏祑祗禔秖秩秪秷稙稚窒笞筮箎篪簭紙紩絁絺緻縶織置翅翐翨職肢胑胝胣胵脂膣膱至致臸舐芝芷茌荎葹蒔蓍藢蘵虱蚇蚩蚳蛭蜘蝕蝨螫"
    "螭螲蟙衹衼袟袲製褫褷襫襹視覟觢觶試詩誌誓誺諟諡謘謚識豉豕豸貰貾質贄赤趍趾跖跮跱踟蹠躑躓軹軾輊迣适逝適遫遲遾邿郅酯釋鈤鈰鉈"
    "鉐鉓鉹鉽銍銴鋕鑕阤阯陟隻雉食飭飾饎馳馹馽駛駤騭騺魑鰣鰤鳲鳷鴙鴟鶒鶳鷘鷙麶黐黹鼫鼭齒齝")
R_INITIAL = set(
    "乳二人仁仍仞任侕侞偌傇儒儴儿兒入冉冗刃刵勷厹叡呥咡唲嗕嚅嚷堧壖壤壬如妊姌婑婼媃媶媷嫆嬈嬬孺容尒屻峏嶸巆帤弱忍惹懹戎扔扰挼"
    "捼揉撋擩擾攘日曘朊枘染柔栠栭栮桵棯楉楺榕榮榵樲橈橍橤橪毦毧氄汝汭洏洱洳渃溶溽潤濡瀜瀼烿然煣熔熱燃燸爃爇爙爾牣狨獽珃珥瑞瑢"
    "瓀瓤睿礝礽禳禸稔穰筎箬篛粈糅紉紝絨緌緛縟繞繠纕羢而耎耳聏肉肕肜胹腍芢芮苒若茙茸茹荋荏荵葇葚蒘蒻蓉蓐蕊蕘蕠蕤薷薾蘘蚋蚺蝚蝡"
    "融蠑蠕衈衽袡袽褣褥襓襦訒認讓貳蹂躟軔軟軵輀輮辱遶邇鄀鄏醹鈤鉺銋銣銳鍒鎔閏阮陑陾隢鞣韌韖飪餌饒馹駥駬騥髯髶鬤鮞鰇鴯鴽鵀鶔鶸")
NASAL_FINAL = set(
    "丈上串丳仉仗仩佔倀倡偡傳傷傸傽僎僝儃償儳儴冉凔刪刱剡創剷剼劖勷占厂呥唱商善喘嘗嘽嚐嚵嚷囀囅埏堧場塼塽墇墠墡壖壤壯妝姌姍娼"
    "嫜嫥嫦嫸嬋嬗孀孇孱專尚展山嵼嶂嶄巉川帳常幓幛幝幢幨庄床廛廠張彰徜忏恦悵惉惝愴慞慡懹懺戇戰扇扙拴挻掌搌搧摐摲撋撞撰擅攘攙敞"
    "斬旃旵昌昶晌晱暢暲暷朊杉杖染柵栓栴梉梴棎棧椽榐樁樉樟樿橏橪欃歂殤毚氅氈氚汌汕沾涮淐湛湷湹滻漡漲漳漺潬潸潺澶瀍瀺瀼灀灗灛焋"
    "然煔煘煽熵燀燃爙爽狀狦猖猭獐獑獽玔珃珊琖琩瑏瑑瑒瑼璋瓀瓤產疝痁瘡瘴盞睒瞕瞻磚磛磢礝礵禪禳穰穿窗站章笘篆篹簅粀粘粻綻緛縔縿"
    "繕繟纏纕羶羼耎脹腞腸膞膳膻舛舡舢船艬艭芟苒苫荈莊菖萇蔏蕆薝蘘蘸虥蚺蛅螪蟑蟤蟬蟺蟾衫袡裝裧裮裳襜覘覢觴訕詀詹諂諯謆謪譂譔譧"
    "譫讒讓賗賞賬賺贍赸跚踳躔躟軟輚輲輾轉轏辴辿遄遧邅鄟鄣鄯酁醆釤釧鉆鋋鋓鋹鋿錩鏟鑱長閂閃閶闖闡阮陝障雙霑霜鞝韔顓顫颭饌饘饞騸"
    "騿驏驙驦髯鬤鬯鬺魙鯧鱄鱆鱔鱣鱨鶨鷞鸇黵鼚")
CLAUSE_PUNCT = set("。！？；，、：…—\n.!?;,:")

def clause_final_retroflex(text):
    """子句末字（標點前）為捲舌聲母字清單：邊界拉長＋捲尾音風險。

    risk = base 0.5 + 句尾加權 0.2（封頂 1.0）；舌尖韻再 +0.15。
    只作風險因子輸出，不參與 verdict 判定（裁決仍靠試聽）。
    """
    out, start = [], 0
    for i, c in enumerate(text):
        if c not in CLAUSE_PUNCT:
            continue
        clause = text[start:i]
        # 子句末字：往回找最後一個中文字（略過引號/括號等）
        j = i - 1
        while j >= start and not ('\u4e00' <= text[j] <= '\u9fff'):
            j -= 1
        if j >= start and (text[j] in RETRO or text[j] in APICAL
                           or text[j] in R_INITIAL or text[j] in NASAL_FINAL):
            apical = text[j] in APICAL
            factors = ["clause_final"]
            if apical: factors.append("apical")
            if text[j] in NASAL_FINAL: factors.append("nasal_final")
            if text[j] in R_INITIAL: factors.append("r_initial")
            out.append({"char": text[j], "position": j,
                        "clause": clause.strip(),
                        "apical": apical,
                        "risk_factors": factors,
                        "risk_bonus": 0.2,
                        "risk": min(round(0.5 + 0.2 + (0.15 if apical else 0.0), 2), 1.0),
                        "reason": "句尾捲舌字邊界拉長加捲尾音（近而）"
                                  + ("，舌尖韻最甚" if apical else "")})
        start = i + 1
    return out

def risk_factors(text, clause_final):
    """全文明確風險因子彙總計數（2026-12-31 pattern）。"""
    return {"clause_final_retroflex": len(clause_final),
            "apical_clause_final": sum(1 for c in clause_final if c["apical"]),
            "nasal_final": sum(1 for c in text if c in NASAL_FINAL),
            "r_initial": sum(1 for c in text if c in R_INITIAL)}

def risk(entry, text, start):
    """可解釋的風險分數 0-1：每個加分都對應文獻變項或試聽證據。"""
    score, reasons = 0.0, []
    if entry["strategy"] == "avoid" and entry["status"] == "verified":
        score += 0.55; reasons.append("已驗證觸發詞（試聽證據）")
    elif entry["strategy"] == "watch":
        score += 0.45; reasons.append("過度矯正型觸發（文獻：hypercorrection）")
    elif entry["strategy"] == "reading_substitute":
        score += 0.35; reasons.append("兩岸讀音差異詞（已試聽驗證）" if entry["status"]=="verified" else "兩岸讀音差異詞（待試聽驗證）")
    elif entry["status"] == "pending":
        score += 0.25; reasons.append("pending 條目，未驗證")
    if entry.get("final_class") == "apical":
        score += 0.15; reasons.append("舌尖韻環境較保留對比（Chiu et al. 2020）")
    if entry.get("register") == "formal_compound":
        score += 0.10; reasons.append("正式複合詞，朗讀語域放大對比")
    if start + len(entry["word"]) >= len(text.rstrip("。！？")) - 1:
        score += 0.10; reasons.append("近句尾，易落重音位置")
    return min(round(score, 2), 1.0), reasons

LONG_TEXT_MIN = 200  # 長文本門檻（字元），待 CONVERGENCE 實驗四校準

def salience_context(text):
    """感知顯著性上下文（P0-3）：長度級距決定捲舌軌是否放寬；異讀軌不放寬。"""
    n = len(text)
    return {"char_count": n,
            "length_class": "long" if n >= LONG_TEXT_MIN else "short",
            "retroflex_relaxed": n >= LONG_TEXT_MIN,
            "heteronym_relaxed": False}

def analyze(text):
    hits, occupied = [], [False] * len(text)
    # 最長匹配優先：長詞先佔位，避免「心裡很踏實」與「踏實」重複命中
    for entry in sorted(LEX["entries"], key=lambda e: -len(e["word"])):
        w, i = entry["word"], 0
        while (j := text.find(w, i)) >= 0:
            if not any(occupied[j:j+len(w)]):
                for k in range(j, j+len(w)): occupied[k] = True
                s, reasons = risk(entry, text, j)
                relaxed = False
                cc = entry.get("context_condition")
                if (isinstance(cc, dict) and cc.get("type") == "salience"
                        and entry.get("track") == "retroflex"
                        and len(text) >= cc.get("long_text_min_chars", LONG_TEXT_MIN)):
                    # trigger_contextual：長文本感知顯著性低，保留不改（充實裁決）
                    s = min(s, 0.3); relaxed = True
                    reasons.append("長文本顯著性低，捲舌軌放寬保留（trigger_contextual）")
                hits.append({"word": w, "span": [j, j+len(w)],
                             "strategy": entry["strategy"],
                             "replacement": entry.get("replacement"),
                             "auto_apply": entry.get("auto_apply", False),
                             "status": entry["status"],
                             "risk": s, "reasons": reasons,
                             "track": entry.get("track", "retroflex"),
                             "label": entry.get("label"),
                             "salience_relaxed": relaxed,
                             "needs_llm": not relaxed and not entry.get("auto_apply", False)
                                          and entry["strategy"] != "keep"})
            i = j + len(w)
    hits.sort(key=lambda h: h["span"][0])
    rejected = [p for p in LEX["rejected_patterns"] + LEX["rejected_wording"] if p in text]
    retro = [c for c in text if c in RETRO]
    clause_final = clause_final_retroflex(text)
    return {"text": text, "salience_context": salience_context(text), "hits": hits, "rejected_patterns": rejected,
            "heteronym_hits": heteronym_hits(text),
            "heteronym_table_loaded": HETERONYM_TABLE_LOADED,
            "tn_hits": detect_tn(text),
            "clause_final_retroflex": clause_final,
            "risk_factors": risk_factors(text, clause_final),
            "retroflex_chars": retro,
            "density_per_100": round(len(retro) / max(len(text), 1) * 100, 1),
            "max_risk": max([h["risk"] for h in hits], default=0.0),
            "verdict": ("blocked_rejected" if rejected else
                        "needs_rewrite" if any(h["risk"] >= 0.5 for h in hits) else
                        "review" if hits else "clean")}

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read().strip()
    print(json.dumps(analyze(text), ensure_ascii=False, indent=1))
