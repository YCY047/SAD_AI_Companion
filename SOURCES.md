# 設計項目的來源對照表

整理日期：2026-11-16。這張表列出治療師 AI 和評分 AI 的每個設計項目來自哪裡、我有沒有核對過原文。

「核對狀況」的意思：

- **已核對原文**：我這次直接讀到原始文件，並和專案裡的內容比對過。
- **只核對到摘要**：原文要付費或讀不到，只看到出版社、圖書館或官方網站的摘要。
- **未核對**：憑一般知識寫的，沒有查過原始文獻。引用前要自己找原文。
- **自行設計**：沒有文獻直接這樣寫，是本專案自己訂的。

本專案的所有設計都沒有經過臨床專業人員審核。

## 1. 技巧清單（`prompts/sad_cbt_planning.txt`）

| 項目 | 來源 | 核對狀況 |
|---|---|---|
| CACTUS 的 12 種技巧：Efficiency Evaluation、Pie Chart Technique、Alternative Perspective、Decatastrophizing、Pros and Cons Analysis、Evidence-Based Questioning、Reality Testing、Continuum Technique、Changing Rules to Wishes、Behavior Experiment、Problem-Solving Skills Training、Systematic Exposure | CACTUS 論文 Table 7，以及 CACTUS 公開的計畫 prompt（GitHub `prompts/agent_cbt_llama3.txt`）。12 種全部採用（2026-11-16 起；之前只用其中 7 種） | 2026-11-16 核對：名稱與論文網頁、公開的 prompt 檔相同。我是透過摘要工具讀到的，不是逐字看原文 |
| 測試時選 1 個技巧，製作資料集時（`--teacher`）選 3 個；不分元件 | CACTUS：測試時公開的計畫 prompt 選 1 個技巧；製作資料集時選「最適合的 3 個技巧」（3.1 節、附錄 E.2）。CACTUS 的清單本來就沒有分類 | 2026-11-16 核對到論文網頁和公開的 prompt 檔（透過摘要工具）。現在和 CACTUS 的做法相同 |
| prompt 裡 12 種技巧各一句的說明 | CACTUS 論文 Table 7 的說明 | 2026-11-16 透過摘要工具讀到 Table 7 的改寫，再濃縮成 prompt 裡的句子。不是原文照抄，報告要引用原文時請對照論文。CACTUS 自己公開的計畫 prompt 只列名稱、沒有說明，加上說明是我們的做法 |
| 三個元件：衛教、行為活化、認知重構，以及 prompt 裡每個元件的一句說明 | Melton 等 (2025) 的系統性回顧，「Description of intervention」一段：衛教是「SAD 如何開始和維持、治療的道理」；行為活化是「鼓勵冬季活動」；認知重構針對「常見的憂鬱想法」和「關於冬天、光線、天氣的想法」。出處是 Rohan 的「Coping with the Seasons」療程 | 2026-11-16 核對到論文網頁（透過摘要工具，只讀到前 10 萬字，沒讀到的後半應該是參考文獻和附表）。prompt 把「SAD」改寫成「winter low mood」，因為我們不做診斷 |
| 論文有第四個部分「預防復發」（relapse prevention），我們沒有用 | 同上：療程以它結束，處理對下一個冬天的負面預期 | 沒有採用是自行決定：我們只做一次對話。已寫進知識檔 |
| 行為活化的說明「從個案覺得愉快的活動開始」 | Melton 等 (2025)：行為活化使用 Pleasant Events Schedule（MacPhillamy & Lewinsohn, 1982）來鼓勵冬季活動 | 論文只提到這份工具的名稱，沒有說明怎麼使用。「愉快的活動」是依工具名稱寫的；原始問卷我們沒有讀過，對話裡也不是真的施測 |
| 已拿掉的自訂技巧名稱：Seasonal Pattern Education、Activity Monitoring、Winter Activity Scheduling、Graded Task Assignment | 2026-11-16 前使用 | 文獻裡沒有這些名稱或沒有核對過，已拿掉。`data/train1/` 和更早的對話仍有這些標籤 |

## 2. 季節性評估的四個問題（`prompts/sad_cbt_planning.txt`）

CACTUS 沒有這個步驟；「擬計畫前先做季節性評估」是自行設計。四個問題的內容在 2026-11-16 依 NIMH 和 DSM-5 季節型的條件改寫。

核對方式：NIMH 的網頁（https://www.nimh.nih.gov/health/publications/seasonal-affective-disorder）和 psychdb 對 DSM-5 的整理，都是透過摘要工具讀的，不是逐字看原文。**DSM-5 原書沒有讀過。** psychdb 列出的條文是雙相情緒障礙的版本；用在重複發作的重鬱症時結構相同，這一點是依該頁的說明，沒有對照原書。

| 問題 | 根據 | 核對狀況 |
|---|---|---|
| 季節規律：每年大約同一時間開始（冬季型是晚秋或初冬）、同一時間好轉（春夏） | DSM-5 條件 A（發作和一年中的特定時間有規律的關係）和 B（完全緩解也發生在特定時間）；NIMH：冬季型通常在晚秋或初冬開始，春夏消失 | 已核對（NIMH 網頁；DSM-5 只到 psychdb 的整理） |
| 至少連續 2 年 | DSM-5 條件 C（過去 2 年）；NIMH：至少連續 2 年 | 同上。之前 prompt 寫「超過一年」，比兩個來源都寬鬆，已改正 |
| 其他季節很少低落 | DSM-5 條件 D（一生中季節性發作明顯多於非季節性發作）；NIMH：該季節的發作比其他時間頻繁 | 同上 |
| 冬季型特徵：嗜睡、吃得多且想吃澱粉、變胖、退縮（「冬眠」） | NIMH 列的冬季型特有症狀 | 已核對，項目和 NIMH 相同 |
| 冬季型特徵裡的「沒精神」 | NIMH 把精力下降列在一般憂鬱症狀；DSM-5 對季節性發作的描述包含精力、嗜睡、吃得多、變胖、想吃澱粉 | NIMH 已核對。DSM-5 那句在 psychdb 寫成「prominent energy」，應該是漏字，沒有對照原書 |
| 季節性壓力：低落是不是由每年那個季節固定發生的事造成的 | DSM-5 條件 A 的排除：季節性的心理社會壓力源（例子：每年冬天失業）；NIMH：節日壓力、工作或學校時間表的季節性變化、探親造成的低落不是 SAD | 已核對。prompt 的三個例子都取自這兩個來源；之前的例子「冬季考試、獨自過節」是自己想的，已換掉 |
| 需要轉介的警訊（沒有修改） | 死亡或自傷的念頭：NIMH 列為憂鬱症狀，並建議求助。整年都有症狀：不符合 DSM-5 條件 C、D。異常高昂的情緒：季節型也用於雙相情緒障礙，NIMH 也提到 SAD 在雙相情緒障礙（特別是第二型）較常見。嚴重影響生活：一般安全原則 | 每一項「是警訊」有上述根據；「出現時應轉介而不是繼續對話」是自行設計的安全界線 |
| 「個案還沒說到的事，寫『還不知道』，不要猜」 | 自行設計 | 不是來自文獻。加上的原因是：擬計畫時通常只有個案的第一句話，四個問題多半還答不出來 |

注意：這些條件原本是用來下診斷的。我們只借用它們來描述個案的季節狀況，prompt 仍規定不做診斷；對象是未達診斷標準的冬季低落。

## 3. 每次都用三個元件（`prompts/sad_cbt_planning.txt`）

2026-11-16 起，每次的計畫都要依序包含衛教、行為活化、認知重構三個元件，不再從中選一個。程式會檢查計畫的步驟裡有沒有出現這三個名稱，少一個就重新產生計畫。

| 項目 | 根據 | 核對狀況 |
|---|---|---|
| 三個元件都用 | Melton 等 (2025)：療程包含衛教、行為活化、認知重構、預防復發，沒有依個案挑選元件 | 2026-11-16 核對到論文網頁（透過摘要工具）。論文沒有明講每位參與者都接受全部內容，但也沒有任何挑選的規則 |
| 順序：衛教 → 行為活化 → 認知重構 | 同上：療程從衛教開始，行為活化列在認知重構之前 | 同上 |
| 把三個元件放進同一次對話 | 自行設計 | 論文的療程是 12 次、每次約 1.5 小時的團體課程。我們壓縮成一次 8–20 輪的對話，每個元件只能做到很淺，這一點沒有文獻根據 |
| 技巧和元件怎麼搭配 | 自行設計 | 兩篇論文都沒有說明。prompt 只要求每個選到的技巧至少用在一個步驟裡 |

## 4. 對話準則和界線（`prompts/sad_counselor.txt`）

| 項目 | 來源 | 核對狀況 |
|---|---|---|
| 不說技巧名稱、不強加正向想法、用提問引導 | CACTUS 的回應 prompt（Figure 14） | 未核對（論文的 prompt 是圖片，讀不到文字） |
| 一次只問一個問題、最多 3 句 | 自行設計 | 自行設計 |
| 衛教用「先問、再講、再確認」（ask-tell-ask） | 動機式晤談常用的做法 | 未核對 |
| 個案拒絕或懷疑一個建議後，先問困難在哪裡，不馬上換另一個建議（第 6 條）；不重複問已回答的問題（第 10 條） | 依評審意見加上的規則，見 `PROMPT_CHANGELOG.md` 的 v3。相近的理論：動機式晤談的不急著說服個案、順著抗拒走（Miller & Rollnick） | 自行設計。相近的理論是憑既有知識列的，未核對原文 |
| 要嘗試的步驟：先問個案想試什麼，治療師可以提供兩三個選項，由個案決定，不可以替個案決定（第 8 條） | CTRS 原始量表 Collaboration 6 分：盡量鼓勵個案主動參與，例如提供選擇（`prompts/ctrs_criteria_v2.json`）。行為活化本來就是鼓勵冬季活動（Melton 等 2025） | CTRS 的描述已核對原文（見第 5 節）。「兩三個」這個數量是自行設計。2026-11-16 前的規則是「步驟必須由個案提出，只有個案要求時才給一個例子」，比 CTRS 嚴格，是為了迎合自己寫的評分描述（「強加下一步」）而加的，已放寬 |
| 不診斷、不開光照或藥物處方 | 自行設計的安全界線 | 自行設計 |
| 台灣的求助專線（1925、1995、119、110；1980 不是 24 小時） | 各單位公告 | 未在這次核對，上線前要重新確認 |

## 5. 評分 AI（`score_session.py`、`prompts/`）

| 項目 | 來源 | 核對狀況 |
|---|---|---|
| 6 個項目和每項的問句 | CACTUS 論文 4.1 節 | 已核對原文。我們把 therapist 換成 counselor |
| 0–6 分、6 項平均 5 分以上才保留 | CACTUS 論文 3.1 節「Filtering」和附錄 E.4：每項 0–6 分，6 個 CTRS 項目的平均低於 5.0 的對話會被濾掉 | 2026-11-16 核對到論文網頁（透過摘要工具），門檻和論文相同。論文裡 86.31% 的對話通過，但那是 GPT-3.5 當評審的結果；我們的評審是 Qwen，規則又寫得很嚴，通過比例可能差很多 |
| 各分數的描述（`prompts/ctrs_criteria.json`，0、2、4、6 分） | CTRS 原始量表（Young & Beck, 1980）第 12、13、14、16、17、18 項。CACTUS 公開的 6 個評分 prompt（GitHub `prompts/general_1_understanding.txt` 等）用的也是這些描述 | CTRS 量表先前已核對原文；2026-11-16 另外透過摘要工具讀了 CACTUS 的 6 個評分 prompt，六項的四個分數描述內容都和我們的一致。我們的版本是貼近原文的改寫，並有三處調整：therapist/patient 換成 counselor/client；Understanding 6 分拿掉「非語言的回應（例如語氣）」，因為對話是純文字；Strategy 的問句後面加了 CTRS 的註記「只評策略的品質，不評執行得好不好」（CACTUS 的 prompt 沒有這句）。Collaboration 4、6 分的結尾（建立關係、像一個團隊）之前讀到的檔案不完整，這次由 CACTUS 的 prompt 確認 |
| 2026-11-16 前使用的各分數描述 | 自行撰寫，比 CTRS 嚴格（差異見下表） | 已停用，存在 `backups/ctrs_criteria_20261116_selfwritten.json`。`scores/` 和 `data/teacher_test/scores/` 是用它評的 |
| 評審規則（`prompts/ctrs_scoring.txt`）：介於兩個描述之間時給奇數分（1、3、5）；先仔細讀對話、再看評分標準、再給分；評分要非常嚴格 | CACTUS 公開的評分 prompt，六個檔案的規則相同。「奇數分」和它的例子（議程訂得很好但沒排優先順序，給 5 分）出自 CTRS 原始量表的說明 | 2026-11-16 透過摘要工具讀到，是改寫不是原文照抄。之前自己寫的規則（只評治療師的話、只評這一項、要引用具體的輪次、5–6 分要全程穩定）已拿掉 |
| **和 CACTUS 不同的一處**：沒有採用「有任何不足，不論多小，就是 4 分以下」這一句 | CACTUS 的評分 prompt 有這一句 | 自行決定拿掉。原因：2026-11-16 照原文試評 2 段對話（`data/score_check/`，每項 1 次），12 個分數全部剛好是 4 分，評審的理由都是「不錯但有小缺點，依嚴格標準給 4」。這樣分不出好壞，也不可能達到平均 5 分的門檻。CACTUS 用同一句卻有 86% 通過，推測是它的評審（GPT-3.5）沒有照字面執行。有這一句的版本存在 `backups/ctrs_scoring_20261116_with_cap.txt`，評分檔的 `scoring_version` 是 `ctrs-cactus-20261116`；拿掉後是 `ctrs-cactus-nocap-20261116` |
| 輸出格式：先寫理由（2–4 句），再寫分數；理由可以用中文 | 自行設計 | CACTUS 的格式是「分數, 說明」寫在同一行。我們先寫理由再給分，並用固定的 `Reason:`、`Score:` 讓程式讀取 |
| 一次只評一個項目（6 項各問一次） | CACTUS：6 個項目各有一個 prompt 檔 | 2026-11-16 核對（同上） |
| 每項評 3 次取平均 | 自行設計 | 論文沒有提到篩選時重複評分。論文評估對話時（G-Eval，GPT-4o）的 temperature 是 0.0，我們的評審也是 0，所以三次的分數大多相同（現有 30 個評分檔裡，174 組有 126 組三次完全一樣，其餘最多差 1 分） |
| 對話長度：治療師最早第 12 輪才可以收尾，上限 20 輪 | CACTUS 附錄 E.4：先濾掉格式異常、輪數不在 20–35 輪的對話，再用 CTRS 分數篩選 | 論文的部分在 2026-11-16 核對到論文網頁（透過摘要工具）。**我們沒有照 20–35 輪**，原因是運算時間：實驗室的模型每一輪約 27 秒，20–35 輪的對話每段要 9–16 分鐘。12 這個數字是自行訂的（計畫有 5–7 步，約每步兩輪）。2026-11-17 前是第 8 輪起可以收尾，實跑時出現第 9 輪就結束、計畫沒做完的對話。我們也沒有另外做事後的輪數篩選：因為不到 12 輪不能收尾，太短的對話不會產生 |

### 2026-11-16 前的評分描述和 CTRS 原始量表的差異

已停用的自寫版本有幾處比原始量表嚴格，或加了原始量表沒有的內容。保留這張表，是為了說明舊分數為什麼不能和新分數比較：

| 項目 | 我加的內容 | CTRS 原始量表 |
|---|---|---|
| Collaboration 2 分 | 「引導到治療師自己的結論，或強加下一步」 | 只寫「難以界定個案認為重要的問題，或難以建立關係」 |
| Collaboration 6 分 | 「目標和下一步明顯是個案自己的」 | 「盡量鼓勵個案主動參與（例如提供選擇），像一個團隊」 |
| Guided Discovery 2 分 | 「問題帶有引導性」 | 「過度依賴說服和辯論，但態度是支持的」 |
| Interpersonal Effectiveness 0、2 分 | 「說教」「機械化、制式」 | 「敵意、貶低」；「不耐煩、冷淡、不真誠、缺乏自信」 |
| Understanding 0 分 | 「假設個案沒有表達的感受」 | 沒有這一點 |
| Strategy 6 分 | 「依個案的反應調整」 | 沒有這一點；原始量表註明只評策略的品質，不評執行得好不好 |

這表示舊分數裡 Collaboration 和 Guided Discovery 偏低，有一部分可能是自寫的描述比原始量表嚴格造成的。但新的評審規則「有任何不足就是 4 分以下」比舊規則更嚴，所以新分數不一定比較高。

### CACTUS 的評審有專家驗證，我們的沒有

CACTUS 篩選資料集時用 GPT-3.5 當評審（附錄 E.4），評估模型時用 GPT-4o，並把 GPT-4o 的分數和專家的評分比較（100 段對話；一般諮商技巧的相關係數 0.60，CBT 技巧 0.65）。論文也提到專家指出分數沒有反映某些不符專業標準的地方。

我們的評審是實驗室的 Qwen，和治療師是同一個模型，沒有和任何人的評分比較過。

## 6. 資料

| 項目 | 來源 | 核對狀況 |
|---|---|---|
| 20 位個案的人物設定、負面想法、扭曲類型、reframed thoughts | PatternReframe 資料集，經隊友改寫成 SAD 個案 | 已核對：`reference/patternreframe_original_20.csv` 的 20 筆和個案檔的來源想法完全相同 |
| 測試時治療師看得到個案的摘要（`reference/support_briefs_20.csv`）：求助原因、主要症狀、對生活的影響，加上個案表的姓名、年齡、職業 | CACTUS：測試時的計畫 prompt 和回應 prompt 都有 client information 和 reason for counseling 兩欄 | CACTUS 的部分在 2026-11-16 核對到公開的 prompt 檔（透過摘要工具）。摘要檔是病人 AI 那邊產生的；它的三欄和個案表的 `presenting_concern`、`symptoms`、`daily_life_impact` 相同（症狀有 3 位各少列一項）。注意：約 7 位個案的求助原因用別的說法寫出了負面想法的內容（個案 1、2、6、9、10、14、16），症狀欄也有幾位帶有想法類型的提示（例如個案 12 的 negative selective attention），所以測試時治療師對這些個案已經知道一部分 |
| 製作訓練資料時（`--teacher`）讓治療師另外看到負面想法、扭曲類型和 reframed thoughts | CACTUS 3.1 節和附錄 E.2 的做法 | 已核對原文 |
| SAD 知識（`knowledge/sad_knowledge.md`） | NIMH、DSM-5 摘要、Rohan 2016、Rohan 的治療手冊 | 檔案裡有標來源，這次沒有逐條重新核對 |
| 知識檔不寫光照的亮度、時間和藥物名稱 | 自行設計的安全做法 | 2026-11-16 拿掉。原因：知識檔每一輪都放進 prompt，而界線規定治療師不可以講光照設定或藥物，只靠一句規則擋不可靠 |

## 參考資料

- CACTUS：Lee 等，EMNLP 2024 Findings。https://arxiv.org/html/2407.03103
- CTRS：Young, J. E., & Beck, A. T. (1980). Cognitive Therapy Scale Rating Manual. 我讀到的量表檔案：https://www.yu.edu/sites/default/files/inline-files/Cognitive%20Therapy%20Rating%20Scale%20(CTRS).pdf ；Beck Institute 的正式版本：https://beckinstitute.org/wp-content/uploads/2021/06/CTRS-Full-Documents.pdf （這個檔案我沒有成功讀出文字）
- Melton, S., Wieland, S., Bastounis, A., & Carter, T. (2025). Cognitive behavioural therapy for seasonal affective disorder: a systematic review and meta-analysis. The Cognitive Behaviour Therapist, 18, e41. https://doi.org/10.1017/S1754470X2510024X
- Rohan, K. J. (2009). Coping with the Seasons: A Cognitive-Behavioral Approach to Seasonal Affective Disorder, Therapist Guide. Oxford University Press. https://academic.oup.com/book/40360
- Rohan 等 (2016)，CBT-SAD 與光照治療的隨機試驗。https://psychiatryonline.org/doi/abs/10.1176/appi.ajp.2015.14101293
- Lejuez, C. W., Hopko, D. R., & Hopko, S. D. (2001). A brief behavioral activation treatment for depression: Treatment manual. Behavior Modification, 25, 255–286.
- Martell, C. R., Addis, M. E., & Jacobson, N. S. (2001). Depression in Context: Strategies for Guided Action.
- NIMH，Seasonal Affective Disorder。https://www.nimh.nih.gov/SAD
- DSM-5 季節型的整理：https://www.psychdb.com/mood/1-depression/seasonal-affective-disorder

CTRS 量表的著作權屬於 J. E. Young 和 A. T. Beck（1980）。報告裡如果要附上評分描述，請先確認使用條件。
