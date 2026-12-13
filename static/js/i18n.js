// ============================================================
// Languages (Marathi default, Hindi, English) + spoken results.
// Each entry below is [Marathi, Hindi, English].
// NOTE: have a native speaker read the Marathi/Hindi text once.
// ============================================================
const LANGS = {
  mr: { idx: 0, speech: "mr-IN" },
  hi: { idx: 1, speech: "hi-IN" },
  en: { idx: 2, speech: "en-IN" },
};
let LANG = localStorage.getItem("swayamLakshmiLang");
if (!LANGS[LANG]) LANG = "mr";
const SPEECH = {};

const S = {
  // navigation
  nav_home: ["मुख्य", "घर", "Home"],
  nav_record: ["नोंद", "एंट्री", "Record"],
  nav_record_long: ["", "", " Activity"],
  nav_dash: ["हिशोब", "हिसाब", "Dashboard"],
  nav_risk: ["जोखीम", "जोखिम", "Risk"],
  nav_risk_long: ["", "", " Assessment"],
  nav_support: ["मदत", "मदद", "Support"],

  // home
  home_title: ["स्वयं लक्ष्मी", "स्वयं लक्ष्मी", "Swayam Lakshmi"],
  home_sub: ["घरगुती अन्न व्यवसायांसाठी तुमची डिजिटल खातेवही.", "घर से चलने वाले खाने के कारोबार के लिए आपकी डिजिटल बही।", "Your digital khata for home-run food businesses."],
  greet_morning: ["शुभ प्रभात", "सुप्रभात", "Good morning"],
  greet_day: ["नमस्कार", "नमस्ते", "Namaskar"],
  greet_eve: ["शुभ संध्या", "शुभ संध्या", "Good evening"],
  today_empty: ["अजून नोंद नाही. आजची विक्री नोंदवा, किंवा खाली नमुना व्यवसाय पाहा.", "अभी कोई एंट्री नहीं। आज की बिक्री दर्ज करें, या नीचे नमूना कारोबार देखें।", "No entries yet. Add today’s sale to start your khata, or look around with a sample business below."],
  today_profit_label: ["शेवटचा नफा", "पिछला मुनाफ़ा", "Latest profit"],
  btn_record_today: ["🎙️ आजची विक्री नोंदवा", "🎙️ आज की बिक्री दर्ज करें", "🎙️ Record today’s sale"],
  exploring_title: ["फक्त पाहायचे आहे?", "बस देखना चाहते हैं?", "Just exploring?"],
  exploring_text: ["हिशोब आणि जोखीम लगेच पाहण्यासाठी नमुना व्यवसाय निवडा.", "हिसाब और जोखिम तुरंत देखने के लिए नमूना कारोबार चुनें।", "Load a sample business to see the dashboard and risk reading straight away."],
  signed_in: ["तुमचा नंबर:", "आपका नंबर:", "Signed in as"],
  change_number: ["नंबर बदला", "नंबर बदलें", "change number"],
  clear_records: ["माझ्या नोंदी पुसा", "मेरी एंट्री मिटाएँ", "clear my records"],
  about_summary: ["स्वयं लक्ष्मी बद्दल", "स्वयं लक्ष्मी के बारे में", "About Swayam Lakshmi"],
  about_body: ["स्वयं लक्ष्मी लहान अन्न व्यवसायांना रोजची किंवा आठवड्याची विक्री नोंदवायला, कमाई आणि नफा एका नजरेत पाहायला, आणि व्यवसाय अडचणीत जात असल्यास आधीच इशारा मिळवायला मदत करते — जसा विश्वासू हिशोबनीस खाते पाहताना सांगतो.", "स्वयं लक्ष्मी छोटे खाने के कारोबार को रोज़ या हफ़्ते की बिक्री दर्ज करने, कमाई और मुनाफ़ा एक नज़र में देखने, और कारोबार बिगड़ने से पहले इशारा पाने में मदद करती है — जैसे भरोसेमंद मुनीम बही देखकर बताता है।", "Swayam Lakshmi helps small food businesses record their daily or weekly activity, understand revenue and profit at a glance, and get an early signal when a business pattern starts looking risky — the way a trusted hisheb-nis (accountant) might flag it while going through the khata."],
  about_callout: ["हा एक प्रायोगिक नमुना आहे. आकडे व्यवसायाच्या मालक (आवाजाने किंवा हाताने) भरतात आणि जोखमीचा अंदाज नमुना माहितीवर तयार केला आहे — तो सल्ला नाही, फक्त जवळून पाहण्याचा इशारा आहे.", "यह एक प्रयोगात्मक नमूना है। अंक कारोबार की मालकिन (बोलकर या हाथ से) भरती हैं, और जोखिम का अंदाज़ा नमूना डेटा पर बना है — यह सलाह नहीं, सिर्फ़ ध्यान से देखने का इशारा है।", "This is a working prototype. Numbers are entered by the business owner (by voice or by hand) and the risk model is trained on synthetic proof-of-concept data — treat its signal as a nudge to look closer, not as financial advice."],
  flow1: ["आवाजाने किंवा हाताने नोंद करा", "बोलकर या हाथ से दर्ज करें", "Record activity — by voice or by hand"],
  flow2: ["कमाई आणि खर्च नोंदवा", "कमाई और खर्च दर्ज करें", "Track revenue & expenses"],
  flow3: ["नफा आपोआप दिसतो", "मुनाफ़ा अपने-आप दिखता है", "See profit, automatically"],
  flow4: ["अंदाज कल तपासतो", "अंदाज़ा रुझान जाँचता है", "Model checks the trend"],
  flow5: ["जोखमीचा आधीच इशारा", "जोखिम का पहले से इशारा", "Early flag on business risk"],
  speak: ["🔊 ऐका", "🔊 सुनें", "🔊 Listen"],
  delta_same: ["मागच्या वेळेसारखाच", "पिछली बार जितना ही", "Same as last time"],
  delta_up: ["↑ मागच्या वेळेपेक्षा {d} जास्त", "↑ पिछली बार से {d} ज़्यादा", "↑ up {d} from last time"],
  delta_down: ["↓ मागच्या वेळेपेक्षा {d} कमी", "↓ पिछली बार से {d} कम", "↓ down {d} from last time"],
  delta_first: ["पहिली नोंद", "पहली एंट्री", "First entry"],
  status_need_more: ["स्थिती पाहण्यासाठी आणखी एक नोंद करा", "स्थिति देखने के लिए एक और एंट्री करें", "Add one more entry for a status"],

  // sample data
  sample_stable: ["ठीक चाललेला व्यवसाय", "ठीक चलता कारोबार", "Steady business"],
  sample_watch: ["खर्च वाढत आहे", "खर्च बढ़ रहा है", "Costs creeping up"],
  sample_at_risk: ["विक्री कमी होत आहे", "बिक्री घट रही है", "Sales falling"],
  confirm_sample: ["या नंबरवरच्या सध्याच्या नोंदी नमुन्याने बदलतील. पुढे जायचे?", "इस नंबर की मौजूदा एंट्री नमूने से बदल जाएँगी। आगे बढ़ें?", "This replaces the records saved under your phone number with sample data. Continue?"],
  alert_sample_fail: ["नमुना माहिती आणता आली नाही. पुन्हा प्रयत्न करा.", "नमूना डेटा नहीं ला सके। फिर कोशिश करें।", "Could not load the sample data. Please try again."],
  confirm_clear: ["या नंबरवरच्या सर्व नोंदी पुसायच्या? हे परत करता येणार नाही.", "इस नंबर की सारी एंट्री मिटानी हैं? यह वापस नहीं होगा।", "Delete all records saved under your phone number? This cannot be undone."],
  prompt_phone: ["सुरू करण्यासाठी तुमचा फोन नंबर टाका (तुमच्या नोंदी इतरांपासून वेगळ्या राहतील):", "शुरू करने के लिए अपना फ़ोन नंबर डालें (आपकी एंट्री दूसरों से अलग रहेंगी):", "Enter your phone number to continue (used to keep your records separate from other businesses):"],

  prompt_phone_bad: ["कृपया योग्य फोन नंबर टाका (८ ते १५ अंक).", "कृपया सही फ़ोन नंबर डालें (8 से 15 अंक).", "Please enter a valid phone number (8 to 15 digits)."],
  prompt_pin: ["आता ६ अंकी गुप्त पिन टाका. तो तुमचा डेटा सुरक्षित ठेवतो; दुसऱ्या फोनवर तोच पिन लागेल:", "अब 6 अंकों का गुप्त पिन डालें. यह आपका डेटा सुरक्षित रखता है; दूसरे फ़ोन पर यही पिन चाहिए:", "Now enter a 6-digit secret PIN. It protects your data, and you need the same PIN on another phone:"],
  prompt_pin_bad: ["पिन बरोबर ६ अंकी असला पाहिजे.", "पिन ठीक 6 अंकों का होना चाहिए.", "The PIN must be exactly 6 digits."],
  consent_text: ["स्वयं लक्ष्मी तुमची विक्री, खर्च आणि नफ्याची आकडेवारी तुमच्या फोन नंबर आणि पिनपासून बनवलेल्या खासगी कोडखाली साठवते. तुमचा फोन नंबर स्वतः साठवला जात नाही. आवाजाने नोंद केल्यास आवाज मजकुरात बदलण्यासाठी Google कडे पाठवला जातो आणि रेकॉर्डिंग लगेच हटवले जाते. \"माझ्या नोंदी पुसा\" बटणाने तुम्ही कधीही सर्व नोंदी काढू शकता. ही फक्त सूचना आहे, आर्थिक सल्ला नाही. तुम्ही सहमत आहात का?", "स्वयं लक्ष्मी आपकी बिक्री, खर्च और मुनाफे के आँकड़े आपके फ़ोन नंबर और पिन से बने निजी कोड के नीचे रखती है. आपका फ़ोन नंबर खुद नहीं रखा जाता. आवाज़ से एंट्री करने पर आवाज़ को लिखित रूप में बदलने के लिए Google को भेजा जाता है और रिकॉर्डिंग तुरंत मिटा दी जाती है. \"मेरी एंट्री मिटाएँ\" बटन से आप कभी भी सारी एंट्री हटा सकते हैं. यह सिर्फ़ एक संकेत है, वित्तीय सलाह नहीं. क्या आप सहमत हैं?", "Swayam Lakshmi keeps your sales, expenses and profit numbers under a private code made from your phone number and PIN. Your phone number itself is not stored. If you record by voice, the sound is sent to Google to turn it into text, and the recording is deleted right after. You can delete all your records any time with the \"clear my records\" button. This app gives a hint, not financial advice. Do you agree?"],
  guided_lead: ["मार्गदर्शित आवाज नोंद: पान एकेक प्रश्न विचारेल, तुम्ही फक्त आकडा सांगा. आधी खाली व्यवसायाचा प्रकार निवडा.", "गाइडेड वॉइस एंट्री: पेज एक-एक सवाल पूछेगा, आप सिर्फ़ संख्या बोलिए. पहले नीचे व्यवसाय का प्रकार चुनें.", "Guided voice entry: the page asks one question at a time and you only say the number. Choose the business type below first."],
  guided_start: ["मार्गदर्शित आवाज नोंद सुरू करा", "गाइडेड वॉइस एंट्री शुरू करें", "Start guided voice entry"],
  guided_q_produced: ["आज किती नग बनवले? फक्त आकडा सांगा.", "आज कितने बनाए? सिर्फ़ संख्या बोलिए.", "How many did you make today? Just say the number."],
  guided_q_sold: ["आज किती विकले?", "आज कितने बिके?", "How many did you sell today?"],
  guided_q_price: ["एका नगाची किंमत किती रुपये?", "एक नग का भाव कितने रुपये?", "What is the price of one piece, in rupees?"],
  guided_q_expenses: ["आजचा एकूण खर्च किती रुपये?", "आज का कुल खर्च कितने रुपये?", "What was the total expense today, in rupees?"],
  guided_listening: ["ऐकत आहे… आता आकडा सांगा", "सुन रहा है… अब संख्या बोलिए", "Listening… say the number now"],
  guided_heard: ["ऐकले: “{text}” → {n}", "सुना: “{text}” → {n}", "Heard: “{text}” → {n}"],
  guided_not_understood: ["“{text}” मध्ये आकडा सापडला नाही", "“{text}” में संख्या नहीं मिली", "No number found in “{text}”"],
  guided_retry: ["आकडा समजला नाही. पुन्हा सांगा.", "संख्या समझ नहीं आई. फिर बोलिए.", "I did not catch a number. Please say it again."],
  guided_giveup: ["ऐकू आले नाही. खालच्या रकान्यात आकडा टाईप करा, किंवा पुन्हा सुरू करा.", "सुनाई नहीं दिया. नीचे खाने में संख्या लिखें, या फिर शुरू करें.", "Could not hear a number. Type it in the box below, or start again."],
  guided_done: ["झाले! खालचे आकडे तपासा आणि सेव्ह करा.", "हो गया! नीचे की संख्याएँ जाँचें और सेव करें.", "Done! Check the numbers below, then save."],
  guided_again: ["पुन्हा सांगा", "फिर बोलिए", "Say again"],
  guided_skip: ["वगळा", "छोड़ें", "Skip"],
  guided_stop: ["थांबवा", "रोकें", "Stop"],
  // record page
  rec_eyebrow: ["प्रकरण २ · आजची नोंद", "अध्याय २ · आज की एंट्री", "प्रकरण २ · Today's entry"],
  rec_title: ["व्यवसायाची नोंद", "कारोबार की एंट्री", "Record Business Activity"],
  rec_sub: ["मराठी किंवा हिंदीत बोला, किंवा हाताने भरा — जे सोपे वाटेल ते करा.", "मराठी या हिंदी में बोलें, या हाथ से भरें — जो आसान लगे।", "Speak it in Marathi or Hindi, or fill it in by hand — whichever is faster."],
  voice_title: ["🎙️ बोलून नोंद करा", "🎙️ बोलकर दर्ज करें", "🎙️ Voice entry"],
  voice_lang: ["भाषा", "भाषा", "Language"],
  voice_note_short: ["माईकवर टॅप करा आणि बोला. काही चुकले तर खालचे आकडे बदलता येतात.", "माइक दबाएँ और बोलें। कुछ गलत हो तो नीचे के अंक बदल सकते हैं।", "Tap the mic and speak. If something is wrong, you can change the numbers below."],
  more_info: ["आवाजाच्या नोंदीबद्दल अधिक (English)", "आवाज़ से एंट्री के बारे में और (English)", "More about voice entry"],
  mic_tap: ["बोलण्यासाठी टॅप करा", "बोलने के लिए दबाएँ", "Tap to speak"],
  mic_idle: ["ऐकत नाही", "सुन नहीं रहा", "Not listening"],
  mic_listening: ["ऐकत आहे… बोलून झाल्यावर पुन्हा बटण दाबा", "सुन रहा है… बोलना खत्म होने पर फिर बटन दबाएँ", "Listening… tap again when you finish"],
  mic_stopped: ["थांबले.", "रुक गया।", "Stopped."],
  mic_error: ["त्रुटी: {e}. पुन्हा प्रयत्न करा किंवा हाताने भरा.", "त्रुटि: {e}। फिर कोशिश करें या हाथ से भरें।", "Error: {e}. Try again or type manually."],
  mic_unsupported_short: ["या ब्राउझरमध्ये चालत नाही", "इस ब्राउज़र में नहीं चलता", "Unsupported in this browser"],
  mic_unsupported_box: ["या ब्राउझरमध्ये आवाजाने नोंद चालत नाही. Chrome वापरा, किंवा खाली हाताने भरा.", "इस ब्राउज़र में आवाज़ से एंट्री नहीं चलती। Chrome इस्तेमाल करें, या नीचे हाथ से भरें।", "Voice input isn’t supported in this browser. Use Chrome, or fill the form by hand below."],
  heard: ["ऐकले:", "सुना:", "Heard:"],
  fill_from: ["यावरून आकडे भरा ↓", "इससे अंक भरें ↓", "Fill fields from this ↓"],
  voice_example: ["असे बोला: “वीस डबे बनवले, पंधरा विकले, शंभर रुपये किंमत, आठशे रुपये खर्च.”", "ऐसे बोलें: “बीस डिब्बे बनाए, पंद्रह बिके, सौ रुपये कीमत, आठ सौ रुपये खर्च।”", "Say something like: “twenty made, fifteen sold, price a hundred, expenses eight hundred.”"],
  manual_title: ["✍️ हाताने भरा", "✍️ हाथ से भरें", "✍️ Manual entry"],
  business_type_label: ["व्यवसायाचा प्रकार", "कारोबार का प्रकार", "Business type"],
  produced_label: ["किती बनवले (नग)", "कितना बनाया (नग)", "Quantity produced"],
  sold_label: ["किती विकले (नग)", "कितना बिका (नग)", "Quantity sold"],
  price_label: ["एकाची किंमत (₹)", "एक की कीमत (₹)", "Selling price per unit (₹)"],
  expenses_label: ["एकूण खर्च (₹)", "कुल खर्च (₹)", "Total expenses (₹)"],
  revenue: ["कमाई", "कमाई", "Revenue"],
  expenses: ["खर्च", "खर्च", "Expenses"],
  profit: ["नफा", "मुनाफ़ा", "Profit"],
  save_btn: ["💾 नोंद जतन करा", "💾 एंट्री सेव करें", "💾 Save Business Record"],
  saved_ok: ["✅ नोंद जतन झाली!", "✅ एंट्री सेव हो गई!", "Business activity saved successfully!"],
  save_fail: ["नोंद जतन करता आली नाही. पुन्हा प्रयत्न करा.", "एंट्री सेव नहीं हो सकी। फिर कोशिश करें।", "Could not save the record. Please try again."],

  // dashboard
  dash_eyebrow: ["प्रकरण ३ · एका नजरेत", "अध्याय ३ · एक नज़र में", "प्रकरण ३ · At a glance"],
  dash_title: ["माझा हिशोब", "मेरा हिसाब", "My Business Dashboard"],
  dash_loading: ["तुमच्या नोंदी येत आहेत…", "आपकी एंट्री आ रही हैं…", "Loading your records…"],
  empty_title: ["अजून काही दाखवायला नाही", "अभी दिखाने को कुछ नहीं", "Nothing to show yet"],
  empty_text: ["पहिली नोंद करा, किंवा नमुना व्यवसाय पाहा.", "पहली एंट्री करें, या नमूना कारोबार देखें।", "Add your first record, or look around with a sample business."],
  btn_add_record: ["नोंद करा", "एंट्री जोड़ें", "Add a record"],
  dash_latest_revenue: ["शेवटची कमाई", "पिछली कमाई", "Latest revenue"],
  dash_latest_expenses: ["शेवटचा खर्च", "पिछला खर्च", "Latest expenses"],
  revenue_trend: ["कमाईचा कल", "कमाई का रुझान", "Revenue trend"],
  profit_trend: ["नफ्याचा कल", "मुनाफ़े का रुझान", "Profit trend"],
  view_records: ["📋 सर्व नोंदी पाहा", "📋 सारी एंट्री देखें", "📋 View detailed records"],
  hide_records: ["📋 नोंदी लपवा", "📋 एंट्री छिपाएँ", "📋 Hide detailed records"],
  sum_single: ["💰 या नोंदीचा नफा: {p}", "💰 इस एंट्री का मुनाफ़ा: {p}", "💰 This entry’s profit: {p}"],
  sum_up: ["💰 या वेळचा नफा: {p} — मागच्या वेळेपेक्षा {d} जास्त ↑", "💰 इस बार का मुनाफ़ा: {p} — पिछली बार से {d} ज़्यादा ↑", "💰 This time’s profit: {p} — up {d} from last time ↑"],
  sum_down: ["💰 या वेळचा नफा: {p} — मागच्या वेळेपेक्षा {d} कमी ↓", "💰 इस बार का मुनाफ़ा: {p} — पिछली बार से {d} कम ↓", "💰 This time’s profit: {p} — down {d} from last time ↓"],
  sum_same: ["💰 या वेळचा नफा: {p} — मागच्या वेळेसारखाच →", "💰 इस बार का मुनाफ़ा: {p} — पिछली बार जितना ही →", "💰 This time’s profit: {p} — same as last time →"],
  cap_same: ["{l} साधारण तसेच आहे.", "{l} लगभग वैसा ही है।", "{l} has stayed about the same."],
  cap_rise: ["{l} वाढत आहे. 🙂", "{l} बढ़ रहा है। 🙂", "{l} has been rising overall. 🙂"],
  cap_drop: ["{l} कमी होत आहे — लक्ष द्या. ⚠️", "{l} घट रहा है — ध्यान दें। ⚠️", "{l} has dropped overall — worth a closer look. ⚠️"],

  // risk
  risk_eyebrow: ["प्रकरण ४ · जोखीम", "अध्याय ४ · जोखिम", "प्रकरण ४ · Model reading"],
  risk_title: ["व्यवसायाची जोखीम", "कारोबार की जोखिम", "Business Risk Assessment"],
  risk_loading: ["तपासत आहे…", "जाँच रहे हैं…", "Checking your numbers…"],
  risk_empty_title: ["अजून नोंद नाही", "अभी कोई एंट्री नहीं", "No records yet"],
  risk_empty_text: ["नोंद करा, म्हणजे तुमचा व्यवसाय कसा चालला आहे ते दिसेल. किंवा नमुना पाहा.", "एंट्री करें, तो दिखेगा कि कारोबार कैसा चल रहा है। या नमूना देखें।", "Add a record to see how your business is doing, or try a sample business."],
  need_more_title: ["आणखी एक नोंद हवी", "एक और एंट्री चाहिए", "One more entry to go"],
  need_more_text: ["मागच्या नोंदीशी तुलना होते, म्हणून किमान दोन नोंदी लागतात.", "पिछली एंट्री से तुलना होती है, इसलिए कम से कम दो एंट्री चाहिए।", "The reading compares this entry with the last one, so it needs at least two."],
  status_title: ["सध्याची स्थिती", "मौजूदा स्थिति", "Current business status"],
  g_stable: ["स्थिर", "स्थिर", "Stable"],
  g_watch: ["लक्ष ठेवा", "नज़र रखें", "Watch"],
  g_at_risk: ["धोका", "खतरा", "At risk"],
  risk_prob_label: ["धोक्याची शक्यता", "जोखिम की संभावना", "Risk probability"],
  notice_title: ["काय बदल दिसला?", "क्या बदलाव दिखा?", "What did the system notice?"],
  fine_print: ["हा अंदाज प्रयोगासाठी आहे; तो नमुना (कृत्रिम) माहितीवर तयार केला आहे.", "यह अंदाज़ प्रयोग के लिए है; यह नमूना (कृत्रिम) डेटा पर बना है।", "This risk assessment is a proof-of-concept based on a model trained on synthetic data."],
  band_stable: ["व्यवसाय ठीक चालला आहे", "कारोबार ठीक चल रहा है", "Looks stable"],
  band_watch: ["लक्ष ठेवा", "नज़र रखें", "Worth keeping an eye on"],
  band_at_risk: ["धोक्याचा इशारा", "खतरे का संकेत", "Early risk signal"],
  tip_stable: ["सगळे ठीक दिसत आहे — असेच चालू ठेवा.", "सब ठीक दिख रहा है — ऐसे ही चलाते रहें।", "Things look healthy right now — keep doing what you’re doing."],
  tip_watch: ["घाई नाही, पण पुढच्या नोंदींवर लक्ष ठेवा.", "जल्दी नहीं, पर अगली एंट्री पर नज़र रखें।", "Nothing urgent, but keep an eye on your numbers over the next few entries."],
  tip_at_risk: ["काही धोक्याचे इशारे एकत्र आले आहेत — यावेळी काय बदलले ते पाहा.", "कुछ खतरे के संकेत एक साथ आए हैं — देखें इस बार क्या बदला।", "A few warning signs showed up together — it may help to look closely at what changed this time."],
  w_none: ["मोठा वाईट बदल नाही", "कोई बड़ा बुरा बदलाव नहीं", "No major negative changes"],
  w_none_why: ["मागच्या नोंदीशी तुलना करता काही चिंताजनक दिसत नाही.", "पिछली एंट्री से तुलना में कुछ चिंताजनक नहीं दिखा।", "Nothing concerning compared with the previous record."],
  w_profit: ["मागच्या वेळेपेक्षा नफा कमी झाला", "पिछली बार से मुनाफ़ा घटा", "Profit has decreased compared with the previous record."],
  w_profit_why: ["खर्च वजा जाता हातात कमी पैसे उरले — काय बदलले ते तपासा.", "खर्च के बाद हाथ में कम पैसे बचे — देखें क्या बदला।", "Less money left over after costs than last time — worth checking what changed."],
  w_expense: ["खर्च वाढला", "खर्च बढ़ा", "Expenses have increased."],
  w_expense_why: ["या वेळी जास्त खर्च झाला. असेच होत राहिले तर नफा कमी होतो.", "इस बार ज़्यादा खर्च हुआ। ऐसा चलता रहा तो मुनाफ़ा घटता है।", "You spent more this time. If this keeps happening, it eats into profit."],
  w_unsold: ["न विकलेला माल वाढला", "बिना बिका माल बढ़ा", "Unsold stock has increased."],
  w_unsold_why: ["विकण्यापेक्षा जास्त बनवले. पुढच्या वेळी थोडे कमी बनवा, किंवा उरलेला माल विकण्याचा मार्ग शोधा.", "बिकने से ज़्यादा बनाया। अगली बार थोड़ा कम बनाएँ, या बचा माल बेचने का तरीका खोजें।", "More made than sold. Try making a little less next time, or find ways to sell the extra."],
  w_margin: ["प्रत्येक रुपयामागे नफा कमी झाला", "हर रुपये पर मुनाफ़ा घटा", "Profit margin has decreased."],
  w_margin_why: ["कमावलेल्या प्रत्येक रुपयातून आधीपेक्षा कमी तुमच्याकडे उरते.", "कमाए हर रुपये में से पहले से कम आपके पास बचता है।", "You’re keeping a smaller share of each rupee earned than before."],

  // support
  sup_eyebrow: ["प्रकरण ५ · पुढे येणार", "अध्याय ५ · आगे आएगा", "प्रकरण ५ · Coming next"],
  sup_title: ["मदत आणि संधी", "मदद और अवसर", "Support & Opportunities"],
  sup_callout: ["हे फिचर पुढच्या टप्प्यात येईल.", "यह सुविधा अगले चरण में आएगी।", "This feature is planned for the next stage of the project."],
  sup_body: ["३–६ महिन्यांच्या नोंदी झाल्यावर, तुमच्या व्यवसायाला उपयोगी ठरतील अशा गोष्टी दाखवण्याचा उद्देश आहे:", "३–६ महीने की एंट्री होने पर, आपके कारोबार के काम आने वाली चीज़ें दिखाने का लक्ष्य है:", "After sufficient business history is collected (roughly 3–6 months), Swayam Lakshmi aims to build a business profile and surface potentially relevant:"],
  sup_1: ["सरकारी योजना", "सरकारी योजनाएँ", "Government schemes"],
  sup_2: ["कर्ज", "कर्ज़", "Loans"],
  sup_3: ["आर्थिक मदत", "आर्थिक मदद", "Financial support"],
  sup_4: ["प्रशिक्षणाच्या संधी", "प्रशिक्षण के अवसर", "Training opportunities"],
  sup_warn: ["शिफारसी अधिकृत पात्रता निकषांवर आणि ताज्या योजना माहितीवर आधारित असाव्यात.", "सिफ़ारिशें आधिकारिक पात्रता और ताज़ा योजना जानकारी पर आधारित होनी चाहिए।", "Recommendations should be based on verified official eligibility criteria and updated scheme information."],

  // table columns + business types
  col_business_id: ["नंबर", "नंबर", "Phone"],
  col_business_type: ["प्रकार", "प्रकार", "Type"],
  col_quantity_produced: ["बनवले", "बनाया", "Made"],
  col_quantity_sold: ["विकले", "बिका", "Sold"],
  col_quantity_unsold: ["उरले", "बचा", "Unsold"],
  col_selling_price: ["किंमत", "कीमत", "Price"],
  col_revenue: ["कमाई", "कमाई", "Revenue"],
  col_expenses: ["खर्च", "खर्च", "Expenses"],
  col_profit: ["नफा", "मुनाफ़ा", "Profit"],
  col_profit_margin: ["नफा %", "मुनाफ़ा %", "Margin %"],
  col_unsold_rate: ["उरले %", "बचा %", "Unsold %"],
  bt_Tiffin: ["डबा (टिफिन)", "टिफिन", "Tiffin"],
  bt_Pickle: ["लोणचे", "अचार", "Pickle"],
  bt_Papad: ["पापड", "पापड़", "Papad"],
  bt_Snacks: ["नाश्ता / फराळ", "नाश्ता", "Snacks"],
};

function t(key, vars) {
  const e = S[key];
  let s = e ? e[LANGS[LANG].idx] : key;
  if (vars) Object.keys(vars).forEach(k => { s = s.split("{" + k + "}").join(vars[k]); });
  return s;
}
function btLabel(type) { return S["bt_" + type] ? t("bt_" + type) : type; }
function colLabel(col) { return S["col_" + col] ? t("col_" + col) : col.replace(/_/g, " "); }

function applyI18n() {
  document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = t(el.dataset.i18n); });
  if (typeof setToggleText === "function") setToggleText();
}

function initLanguageUI() {
  document.documentElement.lang = LANG;
  document.querySelectorAll("[data-lang]").forEach(b =>
    b.setAttribute("aria-pressed", b.dataset.lang === LANG ? "true" : "false"));
  const vl = document.getElementById("voiceLang");
  if (vl) vl.value = LANGS[LANG].speech;
  applyI18n();
}

function setLang(l) {
  if (!LANGS[l]) return;
  LANG = l;
  localStorage.setItem("swayamLakshmiLang", l);
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  initLanguageUI();
  if (typeof refreshForLanguage === "function") refreshForLanguage();
}

// Read text aloud in the chosen language. Marathi text is in Devanagari,
// so if the phone has no Marathi voice we fall back to a Hindi one.
function speakText(text) {
  if (!text || !("speechSynthesis" in window)) return false;
  speechSynthesis.cancel();
  const want = LANGS[LANG].speech.toLowerCase();
  const voices = speechSynthesis.getVoices();
  const norm = v => v.lang.replace("_", "-").toLowerCase();
  let v = voices.find(x => norm(x) === want) || voices.find(x => norm(x).startsWith(want.slice(0, 2)));
  if (!v && LANG === "mr") v = voices.find(x => norm(x).startsWith("hi"));
  const u = new SpeechSynthesisUtterance(text);
  u.lang = v ? v.lang : LANGS[LANG].speech;
  if (v) u.voice = v;
  u.rate = 0.9;
  speechSynthesis.speak(u);
  return true;
}
