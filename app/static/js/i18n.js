// UI strings. English, Hindi and Marathi are complete; Gujarati, Bengali, Tamil and Telugu translate the core
// voice flow and fall back to English for admin screens. Bhojpuri uses the Hindi interface.
const EN = {
  tagline: 'Voice for every household',
  nav_talk: 'Talk', nav_overview: 'Balance', nav_ledger: 'Ledger', nav_family: 'Family', nav_help: 'Help',
  welcome_title: 'One family. Two locations. One shared voice.',
  welcome_sub: 'Speak to record ration, see what is left, and protect your entitlement.',
  choose_language: 'Choose your language', beta: 'beta',
  try_demo: 'Try the demo family', create_hh: 'Create my household', join_hh: 'Join with a code', join_ph: 'HISSA-XXXXX', join_go: 'Join',
  who_are_you: 'Who is speaking?', trust_line: 'No Aadhaar or ration card number needed. Official data here is simulated.',
  speak_tap: 'Tap to speak', listening: 'Listening…', thinking: 'Thinking…', speaking: 'Speaking…', tap_stop: 'Tap to stop',
  hello: 'Namaste, {name}', speaking_as: 'Speaking as',
  ready_hint: 'Say what you collected, or ask what is left.',
  heard: 'What HISSA heard', reply: 'HISSA says', hear_again: 'Hear again', type_ph: 'Or type here…', send: 'Send',
  hands_free: 'Hands-free', ai_tag: 'AI',
  confirm_title: 'Please confirm this collection', confirm_sub: 'HISSA saves it only after you confirm.', confirm_btn: 'Confirm & save',
  cancel_btn: 'Cancel', say_yes_no: 'You can also say yes or no.', undo_title: 'Remove this entry?', fix_title: 'Change this entry?',
  location: 'Location', member: 'Household member', date_label: 'Date', remove_btn: 'Yes, remove', change_btn: 'Yes, change',
  chip_collect: 'I collected 10 kg rice', chip_left: 'How much is left?', chip_undo: 'Undo last entry', chip_problem: 'Shop gave me less', chip_entitle: 'What is our monthly share?',
  this_month: 'This month', days_left: '{n} days left', simulated: 'Simulated data', kg: 'kg', of_kg: 'of {n} kg',
  official_left: 'Official record: left', family_left: 'Family reports: left', safe_collect: 'Safe to collect',
  ring_official: 'Official', ring_family: 'Family',
  insights: 'Insights',
  ins_pattern: '{grain} in {place} was about {avg} kg below the shop record in {count} of {checked} checks. This is a prompt to verify, not proof.',
  ins_month_end: '{n} days left. You can still collect {items}.', ins_over: '{grain}: {over} kg more than the monthly share is recorded.',
  ins_all_collected: 'Your household has collected its full share this month.', ins_awaiting: '{n} entries are waiting for the shop\'s record.',
  ins_all_match: 'All checked entries match the shop\'s records.', ins_none: 'No insights yet. Record a collection to begin.',
  chart_title: 'Last 6 months', legend_ent: 'Monthly share', legend_off: 'Official', legend_rep: 'Family',
  ledger_title: 'Ledger', filter_all: 'All', filter_family: 'Family-reported', filter_official: 'Official (simulated)', show_all: 'Show all', show_less: 'Show less',
  empty_ledger: 'Nothing here yet. Speak to add the first entry.',
  match_ok: 'Matches the shop record', match_diff: '{n} kg {dir} the shop record', dir_below: 'below', dir_above: 'above', match_wait: 'Waiting for the shop record',
  undo: 'Undo', removed_note: '{n} removed entries are kept in the audit trail.', export_csv: 'Download CSV', prepare_complaint: 'Prepare complaint summary',
  by_who: 'by {who}', official_tag: 'Official · simulated',
  family_title: 'Your family', invite_title: 'Invite family', invite_sub: 'Share this code. Anyone with it can join this household.',
  copy_code: 'Copy code', copy_link: 'Copy invite link', copied: 'Copied', share: 'Share',
  add_member: 'Add a family member', name: 'Name', role: 'Role', place: 'Place', language: 'Language', add: 'Add',
  entitlement_title: 'Monthly entitlement (kg)', entitlement_hint: 'Check your ration card. Rice and wheat are illustrative by default.', save: 'Save', saved: 'Saved',
  activity: 'Recent activity', no_activity: 'No activity yet.',
  act_recorded: '{who} recorded {items} in {place}', act_removed: '{who} removed {items}', act_corrected: '{who} corrected an entry to {items}',
  act_joined: '{who} joined', act_grievance: '{who} prepared a complaint summary', act_official: 'Shop record added: {items} in {place}',
  demo_tools: 'Demo tools', demo_tools_sub: 'Play the shop\'s ePoS machine to test the comparison.', sim_add: 'Add shop record',
  reset_demo: 'Reset my entries', reset_confirm: 'Remove the entries made in this session? Simulated records stay.', switch_hh: 'Switch household',
  help_title: 'Help & your rights', helpline: 'Free PDS helpline', call: 'Call 1967', ivrs: 'Anna Sahayata IVRS', whatsapp: 'WhatsApp',
  help_note: 'A difference is a prompt to verify, not proof of wrongdoing.', ask_title: 'Ask HISSA',
  faq_onorc: 'What is One Nation One Ration Card?', faq_collect: 'How do I collect in another state?', faq_rights: 'How much are we entitled to?', faq_refused: 'What if the shop refuses?',
  grievance_title: 'Complaint summary', copy_text: 'Copy text', close: 'Close', grievance_hint: 'Read this to the helpline, or send it on WhatsApp.',
  settings: 'Settings', theme: 'Theme', theme_auto: 'Auto', theme_light: 'Light', theme_dark: 'Dark', text_size: 'Text size',
  voice_engine: 'HISSA\'s voice', voice_natural: 'Natural (AI)', voice_device: 'This device', voice_off: 'Silent', listen_mode: 'Listening', listen_auto: 'Auto (AI first)', listen_browser: 'Browser', listen_ai: 'AI transcription',
  ai_status: 'AI status', ai_on: 'AI helps: {p}', ai_off: 'Rules only (no key set)', handsfree_desc: 'HISSA listens for yes or no by itself.',
  create_title: 'Create your household', hh_name: 'Household name', state: 'State', card_type: 'Ration card type',
  card_phh: 'Priority (5 kg per person)', card_aay: 'Antyodaya (35 kg per household)', persons: 'People in the household', members_h: 'Family members',
  sim_feed: 'Load simulated shop records', create_go: 'Create household', at_home: 'Home', away: 'Away',
  err_offline: 'No connection. Check your internet.', err_generic: 'Something went wrong. Please try again.',
  err_mic_blocked: 'The microphone is blocked. Allow it in your browser, or type below.', err_no_speech: 'I did not hear anything. Tap the mic and try again.',
  err_no_mic: 'No microphone was found.', err_stt_down: 'Voice recognition is unavailable right now. Please type.',
  err_no_recog: 'This browser has no voice recognition. Type below, or use Chrome or Edge.',
  voice_no_device: 'No voice for this language is installed on this device, so HISSA cannot read this aloud. The text is the full reply.',
  voice_hi_fallback: 'Reading this with a Hindi voice because no voice for this language is installed.', err_join: 'That household code was not found.',
  live_update: '{who} updated the family account',
  thread_title: 'Earlier in this chat', thread_clear: 'New conversation', who_you: 'You', who_hissa: 'HISSA', convo_cleared: 'Started a new conversation.', err_stt_slow: 'The voice service is busy. Please tap the mic again, or type.',
  err_insecure: 'The microphone only works on a secure (https) link. Open the https address of this app, or type below.',
  ct_add_member: 'Add family member', ct_call: 'Call the helpline', ct_whatsapp: 'Send on WhatsApp', ct_entitlement: 'Change monthly share', ct_reset: 'Clear my entries', cb_add_member: 'Add member', cb_call: 'Call now', cb_whatsapp: 'Open WhatsApp', cb_entitlement: 'Update share', cb_reset: 'Clear entries', w_speak: 'Speak to start', w_hint: 'Say: try the demo, create a household, or join with a code.', fab_label: 'Speak',
  chip_caps: 'What can I say?',
  warn_dup: 'A similar entry was saved a few minutes ago. Check it is not a repeat before confirming.',
};

const HI = {
  tagline: 'हर परिवार के लिए आवाज़',
  nav_talk: 'बोलें', nav_overview: 'हिसाब', nav_ledger: 'लेखा', nav_family: 'परिवार', nav_help: 'मदद',
  welcome_title: 'एक परिवार। दो जगह। एक साझा आवाज़।',
  welcome_sub: 'बोलकर राशन दर्ज करें, देखें कितना बाकी है, और अपना हक़ सुरक्षित रखें।',
  choose_language: 'अपनी भाषा चुनें', beta: 'बीटा',
  try_demo: 'डेमो परिवार आज़माएँ', create_hh: 'मेरा परिवार बनाएँ', join_hh: 'कोड से जुड़ें', join_ph: 'HISSA-XXXXX', join_go: 'जुड़ें',
  who_are_you: 'कौन बोल रहा है?', trust_line: 'आधार या राशन कार्ड नंबर की ज़रूरत नहीं। यहाँ का सरकारी डेटा नकली (सिम्युलेटेड) है।',
  speak_tap: 'बोलने के लिए दबाएँ', listening: 'सुन रहा हूँ…', thinking: 'सोच रहा हूँ…', speaking: 'बोल रहा हूँ…', tap_stop: 'रोकने के लिए दबाएँ',
  hello: 'नमस्ते, {name}', speaking_as: 'बोलने वाले',
  ready_hint: 'बताइए आपने क्या लिया, या पूछिए कितना बाकी है।',
  heard: 'हिस्सा ने क्या सुना', reply: 'हिस्सा कहता है', hear_again: 'फिर से सुनें', type_ph: 'या यहाँ लिखें…', send: 'भेजें',
  hands_free: 'हाथ बिना', ai_tag: 'AI',
  confirm_title: 'कृपया इस प्राप्ति की पुष्टि करें', confirm_sub: 'आपकी पुष्टि के बाद ही हिस्सा इसे सहेजेगा।', confirm_btn: 'पुष्टि करें और सहेजें',
  cancel_btn: 'रद्द करें', say_yes_no: 'आप हाँ या नहीं भी बोल सकते हैं।', undo_title: 'यह प्रविष्टि हटाएँ?', fix_title: 'यह प्रविष्टि बदलें?',
  location: 'जगह', member: 'परिवार का सदस्य', date_label: 'तारीख़', remove_btn: 'हाँ, हटाएँ', change_btn: 'हाँ, बदलें',
  chip_collect: 'मैंने 10 किलो चावल लिया', chip_left: 'कितना बाकी है?', chip_undo: 'पिछली प्रविष्टि हटाओ', chip_problem: 'दुकान ने कम दिया', chip_entitle: 'हमारा मासिक हिस्सा कितना है?',
  this_month: 'इस महीने', days_left: '{n} दिन बाकी', simulated: 'नकली (सिम्युलेटेड) डेटा', kg: 'किलो', of_kg: '{n} किलो में से',
  official_left: 'सरकारी रिकॉर्ड: बाकी', family_left: 'परिवार की बताई: बाकी', safe_collect: 'सुरक्षित रूप से ले सकते हैं',
  ring_official: 'सरकारी', ring_family: 'परिवार',
  insights: 'ज़रूरी बातें',
  ins_pattern: '{place} में {grain} {checked} में से {count} बार दुकान के रिकॉर्ड से लगभग {avg} किलो कम रहा। यह जाँचने का संकेत है, सबूत नहीं।',
  ins_month_end: '{n} दिन बाकी हैं। आप अभी {items} ले सकते हैं।', ins_over: '{grain}: मासिक हिस्से से {over} किलो ज़्यादा दर्ज है।',
  ins_all_collected: 'आपके परिवार ने इस महीने का पूरा हिस्सा ले लिया है।', ins_awaiting: '{n} प्रविष्टियाँ दुकान के रिकॉर्ड का इंतज़ार कर रही हैं।',
  ins_all_match: 'जाँची गई सभी प्रविष्टियाँ दुकान के रिकॉर्ड से मेल खाती हैं।', ins_none: 'अभी कोई बात नहीं। शुरू करने के लिए एक प्राप्ति दर्ज करें।',
  chart_title: 'पिछले 6 महीने', legend_ent: 'मासिक हिस्सा', legend_off: 'सरकारी', legend_rep: 'परिवार',
  ledger_title: 'लेखा-जोखा', filter_all: 'सब', filter_family: 'परिवार की बताई', filter_official: 'सरकारी (नकली)', show_all: 'सब दिखाएँ', show_less: 'कम दिखाएँ',
  empty_ledger: 'यहाँ अभी कुछ नहीं। पहली प्रविष्टि बोलकर जोड़ें।',
  match_ok: 'दुकान के रिकॉर्ड से मेल खाता है', match_diff: 'दुकान के रिकॉर्ड से {n} किलो {dir}', dir_below: 'कम', dir_above: 'ज़्यादा', match_wait: 'दुकान के रिकॉर्ड का इंतज़ार',
  undo: 'वापस लें', removed_note: '{n} हटाई गई प्रविष्टियाँ जाँच-रिकॉर्ड में सुरक्षित हैं।', export_csv: 'CSV डाउनलोड करें', prepare_complaint: 'शिकायत का सारांश बनाएँ',
  by_who: '{who} द्वारा', official_tag: 'सरकारी · नकली',
  family_title: 'आपका परिवार', invite_title: 'परिवार को बुलाएँ', invite_sub: 'यह कोड साझा करें। इसे जानने वाला कोई भी इस परिवार से जुड़ सकता है।',
  copy_code: 'कोड कॉपी करें', copy_link: 'निमंत्रण लिंक कॉपी करें', copied: 'कॉपी हो गया', share: 'साझा करें',
  add_member: 'परिवार का सदस्य जोड़ें', name: 'नाम', role: 'भूमिका', place: 'जगह', language: 'भाषा', add: 'जोड़ें',
  entitlement_title: 'मासिक हक़ (किलो)', entitlement_hint: 'अपने राशन कार्ड पर जाँचें। चावल और गेहूँ यहाँ उदाहरण के लिए हैं।', save: 'सहेजें', saved: 'सहेजा गया',
  activity: 'हाल की गतिविधि', no_activity: 'अभी कोई गतिविधि नहीं।',
  act_recorded: '{who} ने {place} में {items} दर्ज किया', act_removed: '{who} ने {items} हटाया', act_corrected: '{who} ने प्रविष्टि बदलकर {items} की',
  act_joined: '{who} जुड़े', act_grievance: '{who} ने शिकायत का सारांश बनाया', act_official: 'दुकान का रिकॉर्ड जुड़ा: {place} में {items}',
  demo_tools: 'डेमो औज़ार', demo_tools_sub: 'तुलना जाँचने के लिए दुकान की ePoS मशीन बनकर देखें।', sim_add: 'दुकान का रिकॉर्ड जोड़ें',
  reset_demo: 'मेरी प्रविष्टियाँ रीसेट करें', reset_confirm: 'इस सत्र की प्रविष्टियाँ हटा दें? नकली रिकॉर्ड बने रहेंगे।', switch_hh: 'परिवार बदलें',
  help_title: 'मदद और आपके अधिकार', helpline: 'मुफ़्त PDS हेल्पलाइन', call: '1967 पर फ़ोन करें', ivrs: 'अन्न सहायता IVRS', whatsapp: 'व्हाट्सऐप',
  help_note: 'अंतर होना जाँच का संकेत है, गड़बड़ी का सबूत नहीं।', ask_title: 'हिस्सा से पूछें',
  faq_onorc: 'वन नेशन वन राशन कार्ड क्या है?', faq_collect: 'दूसरे राज्य में राशन कैसे लें?', faq_rights: 'हमारा हक़ कितना है?', faq_refused: 'अगर दुकान मना करे तो?',
  grievance_title: 'शिकायत का सारांश', copy_text: 'टेक्स्ट कॉपी करें', close: 'बंद करें', grievance_hint: 'इसे हेल्पलाइन पर पढ़कर सुनाएँ, या व्हाट्सऐप पर भेजें।',
  settings: 'सेटिंग', theme: 'थीम', theme_auto: 'अपने-आप', theme_light: 'हल्का', theme_dark: 'गहरा', text_size: 'अक्षर का आकार',
  voice_engine: 'हिस्सा की आवाज़', voice_natural: 'प्राकृतिक (AI)', voice_device: 'यह डिवाइस', voice_off: 'मौन', listen_mode: 'सुनने का तरीका', listen_auto: 'अपने-आप (AI पहले)', listen_browser: 'ब्राउज़र', listen_ai: 'AI ट्रांसक्रिप्शन',
  ai_status: 'AI की स्थिति', ai_on: 'AI मदद कर रहा है: {p}', ai_off: 'सिर्फ़ नियम (कोई की नहीं)', handsfree_desc: 'हिस्सा हाँ या नहीं अपने-आप सुनता है।',
  create_title: 'अपना परिवार बनाएँ', hh_name: 'परिवार का नाम', state: 'राज्य', card_type: 'राशन कार्ड का प्रकार',
  card_phh: 'प्राथमिकता (प्रति व्यक्ति 5 किलो)', card_aay: 'अंत्योदय (प्रति परिवार 35 किलो)', persons: 'परिवार में लोग', members_h: 'परिवार के सदस्य',
  sim_feed: 'नकली दुकान रिकॉर्ड जोड़ें', create_go: 'परिवार बनाएँ', at_home: 'घर पर', away: 'बाहर',
  err_offline: 'इंटरनेट नहीं है। कनेक्शन जाँचें।', err_generic: 'कुछ गड़बड़ हो गई। कृपया फिर कोशिश करें।',
  err_mic_blocked: 'माइक्रोफ़ोन बंद है। ब्राउज़र में अनुमति दें, या नीचे लिखें।', err_no_speech: 'कुछ सुनाई नहीं दिया। माइक दबाकर फिर कोशिश करें।',
  err_no_mic: 'माइक्रोफ़ोन नहीं मिला।', err_stt_down: 'आवाज़ पहचान अभी उपलब्ध नहीं। कृपया लिखें।',
  err_no_recog: 'इस ब्राउज़र में आवाज़ पहचान नहीं है। नीचे लिखें, या Chrome / Edge इस्तेमाल करें।',
  voice_no_device: 'इस डिवाइस पर इस भाषा की आवाज़ नहीं है, इसलिए हिस्सा इसे बोल नहीं सकता। पूरा जवाब लिखा हुआ है।',
  voice_hi_fallback: 'इस भाषा की आवाज़ नहीं है, इसलिए हिन्दी आवाज़ में पढ़ रहा हूँ।', err_join: 'वह परिवार कोड नहीं मिला।',
  live_update: '{who} ने परिवार का खाता अपडेट किया',
  thread_title: 'इस बातचीत में पहले', thread_clear: 'नई बातचीत', who_you: 'आप', who_hissa: 'हिस्सा', convo_cleared: 'नई बातचीत शुरू हुई।', err_stt_slow: 'आवाज़ सेवा व्यस्त है। कृपया माइक फिर दबाएँ, या लिखें।',
  err_insecure: 'माइक सिर्फ़ सुरक्षित (https) लिंक पर चलता है। ऐप का https पता खोलें, या नीचे लिखें।',
  ct_add_member: 'परिवार में सदस्य जोड़ें', ct_call: 'हेल्पलाइन पर कॉल', ct_whatsapp: 'व्हाट्सऐप पर भेजें', ct_entitlement: 'मासिक हिस्सा बदलें', ct_reset: 'मेरी प्रविष्टियाँ साफ़ करें', cb_add_member: 'सदस्य जोड़ें', cb_call: 'अभी कॉल करें', cb_whatsapp: 'व्हाट्सऐप खोलें', cb_entitlement: 'हिस्सा बदलें', cb_reset: 'साफ़ करें', w_speak: 'बोलकर शुरू करें', w_hint: 'बोलिए: डेमो आज़माओ, परिवार बनाओ, या कोड से जुड़ो।', fab_label: 'बोलिए',
  chip_caps: 'मैं क्या बोल सकता हूँ?',
  warn_dup: 'कुछ मिनट पहले ऐसी ही प्रविष्टि सहेजी गई थी। पक्का करने से पहले देख लें कि यह दोहराव तो नहीं।',
};

const MR = {
  tagline: 'प्रत्येक कुटुंबासाठी आवाज',
  nav_talk: 'बोला', nav_overview: 'हिशेब', nav_ledger: 'नोंदी', nav_family: 'कुटुंब', nav_help: 'मदत',
  welcome_title: 'एक कुटुंब. दोन ठिकाणे. एक सामायिक आवाज.',
  welcome_sub: 'बोलून रेशन नोंदवा, किती शिल्लक आहे ते पहा आणि तुमचा हक्क सुरक्षित ठेवा.',
  choose_language: 'तुमची भाषा निवडा', beta: 'बीटा',
  try_demo: 'डेमो कुटुंब वापरून पहा', create_hh: 'माझे कुटुंब तयार करा', join_hh: 'कोडने सामील व्हा', join_ph: 'HISSA-XXXXX', join_go: 'सामील व्हा',
  who_are_you: 'कोण बोलत आहे?', trust_line: 'आधार किंवा रेशन कार्ड क्रमांक नको. येथील अधिकृत माहिती नमुना (सिम्युलेटेड) आहे.',
  speak_tap: 'बोलण्यासाठी दाबा', listening: 'ऐकत आहे…', thinking: 'विचार करत आहे…', speaking: 'बोलत आहे…', tap_stop: 'थांबवण्यासाठी दाबा',
  hello: 'नमस्कार, {name}', speaking_as: 'बोलणारे',
  ready_hint: 'तुम्ही काय घेतले ते सांगा, किंवा किती शिल्लक आहे ते विचारा.',
  heard: 'हिस्सा ने काय ऐकले', reply: 'हिस्सा म्हणतो', hear_again: 'पुन्हा ऐका', type_ph: 'किंवा येथे लिहा…', send: 'पाठवा',
  hands_free: 'हात न लावता', ai_tag: 'AI',
  confirm_title: 'कृपया या नोंदीची पुष्टी करा', confirm_sub: 'तुमच्या पुष्टीनंतरच हिस्सा ती जतन करेल.', confirm_btn: 'पुष्टी करा आणि जतन करा',
  cancel_btn: 'रद्द करा', say_yes_no: 'तुम्ही हो किंवा नाही असेही म्हणू शकता.', undo_title: 'ही नोंद काढायची?', fix_title: 'ही नोंद बदलायची?',
  location: 'ठिकाण', member: 'कुटुंबातील सदस्य', date_label: 'तारीख', remove_btn: 'हो, काढा', change_btn: 'हो, बदला',
  chip_collect: 'मला 10 किलो तांदूळ मिळाले', chip_left: 'किती शिल्लक आहे?', chip_undo: 'मागची नोंद काढा', chip_problem: 'दुकानाने कमी दिले', chip_entitle: 'आमचा मासिक हिस्सा किती?',
  this_month: 'या महिन्यात', days_left: '{n} दिवस बाकी', simulated: 'नमुना (सिम्युलेटेड) माहिती', kg: 'किलो', of_kg: '{n} किलोपैकी',
  official_left: 'अधिकृत नोंद: शिल्लक', family_left: 'कुटुंबाने सांगितलेले: शिल्लक', safe_collect: 'सुरक्षितपणे घेता येईल',
  ring_official: 'अधिकृत', ring_family: 'कुटुंब',
  insights: 'महत्त्वाचे',
  ins_pattern: '{place} येथे {grain} {checked} पैकी {count} वेळा दुकानाच्या नोंदीपेक्षा सुमारे {avg} किलो कमी होते. हे तपासण्याचा संकेत आहे, पुरावा नाही.',
  ins_month_end: '{n} दिवस बाकी. तुम्ही अजून {items} घेऊ शकता.', ins_over: '{grain}: मासिक हिश्शापेक्षा {over} किलो जास्त नोंदले आहे.',
  ins_all_collected: 'तुमच्या कुटुंबाने या महिन्याचा पूर्ण हिस्सा घेतला आहे.', ins_awaiting: '{n} नोंदी दुकानाच्या नोंदीची वाट पाहत आहेत.',
  ins_all_match: 'तपासलेल्या सर्व नोंदी दुकानाच्या नोंदींशी जुळतात.', ins_none: 'अजून काही नाही. सुरू करण्यासाठी एक नोंद करा.',
  chart_title: 'गेले 6 महिने', legend_ent: 'मासिक हिस्सा', legend_off: 'अधिकृत', legend_rep: 'कुटुंब',
  ledger_title: 'नोंदी', filter_all: 'सर्व', filter_family: 'कुटुंबाने सांगितलेले', filter_official: 'अधिकृत (नमुना)', show_all: 'सर्व दाखवा', show_less: 'कमी दाखवा',
  empty_ledger: 'येथे अजून काही नाही. बोलून पहिली नोंद जोडा.',
  match_ok: 'दुकानाच्या नोंदीशी जुळते', match_diff: 'दुकानाच्या नोंदीपेक्षा {n} किलो {dir}', dir_below: 'कमी', dir_above: 'जास्त', match_wait: 'दुकानाच्या नोंदीची प्रतीक्षा',
  undo: 'मागे घ्या', removed_note: '{n} काढलेल्या नोंदी तपासणी नोंदीत सुरक्षित आहेत.', export_csv: 'CSV डाउनलोड करा', prepare_complaint: 'तक्रारीचा सारांश तयार करा',
  by_who: '{who} यांनी', official_tag: 'अधिकृत · नमुना',
  family_title: 'तुमचे कुटुंब', invite_title: 'कुटुंबाला बोलवा', invite_sub: 'हा कोड शेअर करा. तो असलेला कोणीही या कुटुंबात सामील होऊ शकतो.',
  copy_code: 'कोड कॉपी करा', copy_link: 'आमंत्रण लिंक कॉपी करा', copied: 'कॉपी झाले', share: 'शेअर करा',
  add_member: 'कुटुंबातील सदस्य जोडा', name: 'नाव', role: 'भूमिका', place: 'ठिकाण', language: 'भाषा', add: 'जोडा',
  entitlement_title: 'मासिक हक्क (किलो)', entitlement_hint: 'तुमच्या रेशन कार्डवर तपासा. तांदूळ आणि गहू येथे उदाहरणादाखल आहेत.', save: 'जतन करा', saved: 'जतन केले',
  activity: 'अलीकडील हालचाल', no_activity: 'अजून काही हालचाल नाही.',
  act_recorded: '{who} यांनी {place} येथे {items} नोंदवले', act_removed: '{who} यांनी {items} काढले', act_corrected: '{who} यांनी नोंद बदलून {items} केली',
  act_joined: '{who} सामील झाले', act_grievance: '{who} यांनी तक्रारीचा सारांश तयार केला', act_official: 'दुकानाची नोंद जोडली: {place} येथे {items}',
  demo_tools: 'डेमो साधने', demo_tools_sub: 'तुलना तपासण्यासाठी दुकानाची ePoS मशीन बनून पहा.', sim_add: 'दुकानाची नोंद जोडा',
  reset_demo: 'माझ्या नोंदी रीसेट करा', reset_confirm: 'या सत्रातील नोंदी काढायच्या? नमुना नोंदी राहतील.', switch_hh: 'कुटुंब बदला',
  help_title: 'मदत आणि तुमचे हक्क', helpline: 'मोफत PDS हेल्पलाइन', call: '1967 वर फोन करा', ivrs: 'अन्न सहायता IVRS', whatsapp: 'व्हॉट्सअॅप',
  help_note: 'फरक असणे हा तपासण्याचा संकेत आहे, गैरप्रकाराचा पुरावा नाही.', ask_title: 'हिस्सा ला विचारा',
  faq_onorc: 'वन नेशन वन रेशन कार्ड म्हणजे काय?', faq_collect: 'दुसऱ्या राज्यात रेशन कसे घ्यावे?', faq_rights: 'आमचा हक्क किती आहे?', faq_refused: 'दुकानाने नकार दिला तर?',
  grievance_title: 'तक्रारीचा सारांश', copy_text: 'मजकूर कॉपी करा', close: 'बंद करा', grievance_hint: 'हे हेल्पलाइनला वाचून सांगा, किंवा व्हॉट्सअॅपवर पाठवा.',
  settings: 'सेटिंग्ज', theme: 'थीम', theme_auto: 'आपोआप', theme_light: 'फिकट', theme_dark: 'गडद', text_size: 'अक्षरांचा आकार',
  voice_engine: 'हिस्साचा आवाज', voice_natural: 'नैसर्गिक (AI)', voice_device: 'हे डिव्हाइस', voice_off: 'शांत', listen_mode: 'ऐकण्याची पद्धत', listen_auto: 'आपोआप (AI प्रथम)', listen_browser: 'ब्राउझर', listen_ai: 'AI ट्रान्सक्रिप्शन',
  ai_status: 'AI स्थिती', ai_on: 'AI मदत करत आहे: {p}', ai_off: 'फक्त नियम (की नाही)', handsfree_desc: 'हिस्सा हो किंवा नाही आपोआप ऐकतो.',
  create_title: 'तुमचे कुटुंब तयार करा', hh_name: 'कुटुंबाचे नाव', state: 'राज्य', card_type: 'रेशन कार्डचा प्रकार',
  card_phh: 'प्राधान्य (प्रति व्यक्ती 5 किलो)', card_aay: 'अंत्योदय (प्रति कुटुंब 35 किलो)', persons: 'कुटुंबातील माणसे', members_h: 'कुटुंबातील सदस्य',
  sim_feed: 'नमुना दुकान नोंदी जोडा', create_go: 'कुटुंब तयार करा', at_home: 'घरी', away: 'बाहेर',
  err_offline: 'इंटरनेट नाही. कनेक्शन तपासा.', err_generic: 'काहीतरी चूक झाली. कृपया पुन्हा प्रयत्न करा.',
  err_mic_blocked: 'मायक्रोफोन बंद आहे. ब्राउझरमध्ये परवानगी द्या, किंवा खाली लिहा.', err_no_speech: 'काही ऐकू आले नाही. माइक दाबून पुन्हा प्रयत्न करा.',
  err_no_mic: 'मायक्रोफोन सापडला नाही.', err_stt_down: 'आवाज ओळख सध्या उपलब्ध नाही. कृपया लिहा.',
  err_no_recog: 'या ब्राउझरमध्ये आवाज ओळख नाही. खाली लिहा, किंवा Chrome / Edge वापरा.',
  voice_no_device: 'या डिव्हाइसवर या भाषेचा आवाज नाही, म्हणून हिस्सा हे बोलू शकत नाही. पूर्ण उत्तर लिहिलेले आहे.',
  voice_hi_fallback: 'या भाषेचा आवाज नाही, म्हणून हिंदी आवाजात वाचत आहे.', err_join: 'तो कुटुंब कोड सापडला नाही.',
  live_update: '{who} यांनी कुटुंबाचे खाते अद्ययावत केले',
  thread_title: 'या संभाषणात आधी', thread_clear: 'नवे संभाषण', who_you: 'तुम्ही', who_hissa: 'हिस्सा', convo_cleared: 'नवे संभाषण सुरू झाले.', err_stt_slow: 'आवाज सेवा व्यस्त आहे. कृपया माइक पुन्हा दाबा, किंवा लिहा.',
  err_insecure: 'माइक फक्त सुरक्षित (https) लिंकवर चालतो. अॅपचा https पत्ता उघडा, किंवा खाली लिहा.',
  ct_add_member: 'कुटुंबात सदस्य जोडा', ct_call: 'हेल्पलाइनला कॉल', ct_whatsapp: 'व्हॉट्सअॅपवर पाठवा', ct_entitlement: 'मासिक हिस्सा बदला', ct_reset: 'माझ्या नोंदी साफ करा', cb_add_member: 'सदस्य जोडा', cb_call: 'आत्ता कॉल करा', cb_whatsapp: 'व्हॉट्सअॅप उघडा', cb_entitlement: 'हिस्सा बदला', cb_reset: 'साफ करा', w_speak: 'बोलून सुरू करा', w_hint: 'म्हणा: डेमो वापरून पहा, कुटुंब तयार करा, किंवा कोडने जोडा.', fab_label: 'बोला',
  chip_caps: 'मी काय बोलू शकतो?',
  warn_dup: 'काही मिनिटांपूर्वी अशीच नोंद जतन केली होती. पक्की करण्यापूर्वी ती पुनरावृत्ती नाही ना ते पाहा.',
};

// Core voice flow only; every other key falls back to English.
const GU = {
  nav_talk: 'વાત કરો', nav_overview: 'બાકી', nav_ledger: 'હિસાબ', nav_family: 'પરિવાર', nav_help: 'મદદ',
  welcome_title: 'એક પરિવાર. બે જગ્યા. એક સહિયારો અવાજ.', welcome_sub: 'બોલીને રાશન નોંધો, કેટલું બાકી છે તે જુઓ અને તમારો હક સુરક્ષિત રાખો.',
  choose_language: 'તમારી ભાષા પસંદ કરો', try_demo: 'ડેમો પરિવાર અજમાવો', create_hh: 'મારો પરિવાર બનાવો', join_hh: 'કોડથી જોડાઓ',
  speak_tap: 'બોલવા માટે દબાવો', listening: 'સાંભળી રહ્યો છું…', thinking: 'વિચારી રહ્યો છું…', speaking: 'બોલી રહ્યો છું…', tap_stop: 'રોકવા દબાવો',
  thread_title: 'આ વાતચીતમાં પહેલાં', thread_clear: 'નવી વાતચીત', who_you: 'તમે', who_hissa: 'હિસ્સા',
  heard: 'HISSA એ શું સાંભળ્યું', reply: 'HISSA કહે છે', hear_again: 'ફરી સાંભળો', type_ph: 'અથવા અહીં લખો…', send: 'મોકલો',
  confirm_title: 'કૃપા કરીને આ નોંધની પુષ્ટિ કરો', confirm_sub: 'તમે પુષ્ટિ કરશો પછી જ HISSA સાચવશે.', confirm_btn: 'પુષ્ટિ કરો અને સાચવો', cancel_btn: 'રદ કરો', say_yes_no: 'તમે હા અથવા ના પણ કહી શકો.',
  chip_collect: 'મેં 10 કિલો ચોખા લીધા', chip_left: 'કેટલું બાકી છે?', chip_undo: 'છેલ્લી એન્ટ્રી કાઢો', chip_problem: 'દુકાને ઓછું આપ્યું',
  this_month: 'આ મહિને', days_left: '{n} દિવસ બાકી', official_left: 'સરકારી રેકોર્ડ: બાકી', family_left: 'પરિવારના કહેવા મુજબ: બાકી', safe_collect: 'લેવા માટે સુરક્ષિત', kg: 'કિલો',
  ledger_title: 'હિસાબ', match_ok: 'દુકાનના રેકોર્ડ સાથે મેળ ખાય છે', match_diff: 'દુકાનના રેકોર્ડથી {n} કિલો {dir}', dir_below: 'ઓછું', dir_above: 'વધુ', match_wait: 'દુકાનના રેકોર્ડની રાહ',
  undo: 'પાછું લો', helpline: 'મફત PDS હેલ્પલાઇન', call: '1967 પર ફોન કરો', help_title: 'મદદ અને તમારા હક', location: 'સ્થળ', member: 'પરિવારના સભ્ય',
  err_mic_blocked: 'માઇક્રોફોન બંધ છે. બ્રાઉઝરમાં પરવાનગી આપો અથવા નીચે લખો.', err_no_speech: 'મને કંઈ સંભળાયું નહીં. માઇક દબાવીને ફરી પ્રયત્ન કરો.', err_generic: 'કંઈક ખોટું થયું. ફરી પ્રયત્ન કરો.',
};
const BN = {
  nav_talk: 'কথা বলুন', nav_overview: 'হিসাব', nav_ledger: 'খতিয়ান', nav_family: 'পরিবার', nav_help: 'সহায়তা',
  welcome_title: 'এক পরিবার। দুই জায়গা। একটি যৌথ কণ্ঠ।', welcome_sub: 'কথা বলে রেশন লিখুন, কত বাকি দেখুন, আর আপনার প্রাপ্য সুরক্ষিত রাখুন।',
  choose_language: 'আপনার ভাষা বেছে নিন', try_demo: 'ডেমো পরিবার চেষ্টা করুন', create_hh: 'আমার পরিবার তৈরি করুন', join_hh: 'কোড দিয়ে যোগ দিন',
  speak_tap: 'বলতে চাপুন', listening: 'শুনছি…', thinking: 'ভাবছি…', speaking: 'বলছি…', tap_stop: 'থামাতে চাপুন',
  thread_title: 'এই কথোপকথনে আগে', thread_clear: 'নতুন কথোপকথন', who_you: 'আপনি', who_hissa: 'হিস্সা',
  heard: 'HISSA যা শুনেছে', reply: 'HISSA বলছে', hear_again: 'আবার শুনুন', type_ph: 'অথবা এখানে লিখুন…', send: 'পাঠান',
  confirm_title: 'অনুগ্রহ করে এই এন্ট্রি নিশ্চিত করুন', confirm_sub: 'আপনি নিশ্চিত করলেই HISSA সংরক্ষণ করবে।', confirm_btn: 'নিশ্চিত করুন ও সংরক্ষণ', cancel_btn: 'বাতিল', say_yes_no: 'আপনি হ্যাঁ বা না-ও বলতে পারেন।',
  chip_collect: 'আমি 10 কেজি চাল নিয়েছি', chip_left: 'কত বাকি আছে?', chip_undo: 'শেষ এন্ট্রি মুছুন', chip_problem: 'দোকান কম দিয়েছে',
  this_month: 'এই মাসে', days_left: '{n} দিন বাকি', official_left: 'সরকারি রেকর্ড: বাকি', family_left: 'পরিবারের বলা: বাকি', safe_collect: 'নিরাপদে নেওয়া যাবে', kg: 'কেজি',
  ledger_title: 'খতিয়ান', match_ok: 'দোকানের রেকর্ডের সঙ্গে মিলেছে', match_diff: 'দোকানের রেকর্ডের চেয়ে {n} কেজি {dir}', dir_below: 'কম', dir_above: 'বেশি', match_wait: 'দোকানের রেকর্ডের অপেক্ষা',
  undo: 'ফিরিয়ে নিন', helpline: 'বিনামূল্যের PDS হেল্পলাইন', call: '1967-এ ফোন করুন', help_title: 'সহায়তা ও আপনার অধিকার', location: 'স্থান', member: 'পরিবারের সদস্য',
  err_mic_blocked: 'মাইক্রোফোন বন্ধ। ব্রাউজারে অনুমতি দিন বা নিচে লিখুন।', err_no_speech: 'কিছু শুনতে পাইনি। মাইক চেপে আবার চেষ্টা করুন।', err_generic: 'কিছু ভুল হয়েছে। আবার চেষ্টা করুন।',
};
const TA = {
  nav_talk: 'பேசுங்கள்', nav_overview: 'இருப்பு', nav_ledger: 'கணக்கு', nav_family: 'குடும்பம்', nav_help: 'உதவி',
  welcome_title: 'ஒரு குடும்பம். இரு இடங்கள். ஒரு பகிரப்பட்ட குரல்.', welcome_sub: 'பேசி ரேஷனைப் பதிவு செய்யுங்கள், மீதம் எவ்வளவு என்று பாருங்கள், உங்கள் உரிமையைப் பாதுகாருங்கள்.',
  choose_language: 'உங்கள் மொழியைத் தேர்ந்தெடுங்கள்', try_demo: 'டெமோ குடும்பத்தை முயலுங்கள்', create_hh: 'என் குடும்பத்தை உருவாக்கு', join_hh: 'குறியீட்டுடன் சேருங்கள்',
  speak_tap: 'பேச தட்டுங்கள்', listening: 'கேட்கிறேன்…', thinking: 'யோசிக்கிறேன்…', speaking: 'பேசுகிறேன்…', tap_stop: 'நிறுத்த தட்டுங்கள்',
  thread_title: 'இந்த உரையாடலில் முன்பு', thread_clear: 'புதிய உரையாடல்', who_you: 'நீங்கள்', who_hissa: 'ஹிஸ்ஸா',
  heard: 'HISSA கேட்டது', reply: 'HISSA சொல்கிறது', hear_again: 'மீண்டும் கேளுங்கள்', type_ph: 'அல்லது இங்கே தட்டச்சு செய்யுங்கள்…', send: 'அனுப்பு',
  confirm_title: 'இந்தப் பதிவை உறுதிப்படுத்துங்கள்', confirm_sub: 'நீங்கள் உறுதிப்படுத்திய பிறகே HISSA சேமிக்கும்.', confirm_btn: 'உறுதிசெய்து சேமி', cancel_btn: 'ரத்து', say_yes_no: 'ஆம் அல்லது இல்லை என்றும் சொல்லலாம்.',
  chip_collect: 'நான் 10 கிலோ அரிசி வாங்கினேன்', chip_left: 'எவ்வளவு மீதம்?', chip_undo: 'கடைசி பதிவை நீக்கு', chip_problem: 'கடை குறைவாகக் கொடுத்தது',
  this_month: 'இந்த மாதம்', days_left: '{n} நாட்கள் உள்ளன', official_left: 'அதிகாரப்பூர்வ பதிவு: மீதம்', family_left: 'குடும்பம் சொன்னது: மீதம்', safe_collect: 'பாதுகாப்பாக வாங்கலாம்', kg: 'கிலோ',
  ledger_title: 'கணக்கு', match_ok: 'கடை பதிவுடன் பொருந்துகிறது', match_diff: 'கடை பதிவை விட {n} கிலோ {dir}', dir_below: 'குறைவு', dir_above: 'அதிகம்', match_wait: 'கடை பதிவுக்காகக் காத்திருக்கிறது',
  undo: 'நீக்கு', helpline: 'இலவச PDS உதவி எண்', call: '1967 ஐ அழையுங்கள்', help_title: 'உதவி மற்றும் உங்கள் உரிமைகள்', location: 'இடம்', member: 'குடும்ப உறுப்பினர்',
  err_mic_blocked: 'மைக் தடுக்கப்பட்டுள்ளது. உலாவியில் அனுமதியுங்கள் அல்லது கீழே தட்டச்சு செய்யுங்கள்.', err_no_speech: 'எதுவும் கேட்கவில்லை. மைக்கைத் தட்டி மீண்டும் முயலுங்கள்.', err_generic: 'ஏதோ தவறு நடந்தது. மீண்டும் முயலுங்கள்.',
};
const TE = {
  nav_talk: 'మాట్లాడండి', nav_overview: 'నిల్వ', nav_ledger: 'ఖాతా', nav_family: 'కుటుంబం', nav_help: 'సహాయం',
  welcome_title: 'ఒక కుటుంబం. రెండు చోట్లు. ఒక ఉమ్మడి గొంతు.', welcome_sub: 'మాట్లాడి రేషన్ నమోదు చేయండి, ఎంత మిగిలిందో చూడండి, మీ హక్కును కాపాడుకోండి.',
  choose_language: 'మీ భాషను ఎంచుకోండి', try_demo: 'డెమో కుటుంబాన్ని ప్రయత్నించండి', create_hh: 'నా కుటుంబాన్ని సృష్టించు', join_hh: 'కోడ్‌తో చేరండి',
  speak_tap: 'మాట్లాడటానికి నొక్కండి', listening: 'వింటున్నాను…', thinking: 'ఆలోచిస్తున్నాను…', speaking: 'మాట్లాడుతున్నాను…', tap_stop: 'ఆపడానికి నొక్కండి',
  thread_title: 'ఈ సంభాషణలో ముందు', thread_clear: 'కొత్త సంభాషణ', who_you: 'మీరు', who_hissa: 'హిస్సా',
  heard: 'HISSA విన్నది', reply: 'HISSA చెబుతోంది', hear_again: 'మళ్లీ వినండి', type_ph: 'లేదా ఇక్కడ టైప్ చేయండి…', send: 'పంపు',
  confirm_title: 'దయచేసి ఈ నమోదును నిర్ధారించండి', confirm_sub: 'మీరు నిర్ధారించిన తర్వాతే HISSA సేవ్ చేస్తుంది.', confirm_btn: 'నిర్ధారించి సేవ్ చేయి', cancel_btn: 'రద్దు', say_yes_no: 'అవును లేదా కాదు అని కూడా చెప్పవచ్చు.',
  chip_collect: 'నేను 10 కిలోల బియ్యం తీసుకున్నాను', chip_left: 'ఎంత మిగిలింది?', chip_undo: 'చివరి నమోదు తొలగించు', chip_problem: 'దుకాణం తక్కువ ఇచ్చింది',
  this_month: 'ఈ నెల', days_left: '{n} రోజులు మిగిలాయి', official_left: 'అధికారిక రికార్డు: మిగిలింది', family_left: 'కుటుంబం చెప్పినది: మిగిలింది', safe_collect: 'సురక్షితంగా తీసుకోగలిగేది', kg: 'కిలోలు',
  ledger_title: 'ఖాతా', match_ok: 'దుకాణం రికార్డుతో సరిపోతోంది', match_diff: 'దుకాణం రికార్డు కంటే {n} కిలోలు {dir}', dir_below: 'తక్కువ', dir_above: 'ఎక్కువ', match_wait: 'దుకాణం రికార్డు కోసం వేచి ఉంది',
  undo: 'వెనక్కి', helpline: 'ఉచిత PDS హెల్ప్‌లైన్', call: '1967 కి ఫోన్ చేయండి', help_title: 'సహాయం మరియు మీ హక్కులు', location: 'ప్రదేశం', member: 'కుటుంబ సభ్యుడు',
  err_mic_blocked: 'మైక్రోఫోన్ బ్లాక్ అయ్యింది. బ్రౌజర్‌లో అనుమతించండి లేదా కింద టైప్ చేయండి.', err_no_speech: 'ఏమీ వినబడలేదు. మైక్ నొక్కి మళ్లీ ప్రయత్నించండి.', err_generic: 'ఏదో తప్పు జరిగింది. మళ్లీ ప్రయత్నించండి.',
};

const TABLES = { en: EN, hi: HI, bho: HI, mr: MR, gu: GU, bn: BN, ta: TA, te: TE };
const LOCALES = { en: 'en-IN', hi: 'hi-IN', bho: 'hi-IN', mr: 'mr-IN', gu: 'gu-IN', bn: 'bn-IN', ta: 'ta-IN', te: 'te-IN' };
export const LANGS = [
  { code: 'en', native: 'English' }, { code: 'hi', native: 'हिन्दी' }, { code: 'bho', native: 'भोजपुरी' }, { code: 'mr', native: 'मराठी' },
  { code: 'gu', native: 'ગુજરાતી', beta: true }, { code: 'bn', native: 'বাংলা', beta: true }, { code: 'ta', native: 'தமிழ்', beta: true }, { code: 'te', native: 'తెలుగు', beta: true },
];

let lang = 'hi';
export const getLang = () => lang;
export function setLang(code) {
  lang = TABLES[code] ? code : 'hi';
  document.documentElement.lang = lang === 'bho' ? 'hi' : lang;
}
export function t(key, params = {}) {
  const raw = (TABLES[lang] && TABLES[lang][key]) ?? EN[key] ?? key;
  return raw.replace(/\{(\w+)\}/g, (_, k) => (params[k] ?? ''));
}
export const hasKey = (key) => Boolean(TABLES[lang] && TABLES[lang][key]);

const nf = () => new Intl.NumberFormat(`${LOCALES[lang]}-u-nu-latn`, { maximumFractionDigits: 2 });
export const fmt = (n) => nf().format(Number(n) || 0);
export function fmtDate(iso) {
  const d = new Date(`${iso}T00:00:00`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString(`${LOCALES[lang]}-u-nu-latn`, { day: 'numeric', month: 'short' });
}
export function fmtMonth(ym, long = true) {
  const d = new Date(`${ym}-01T00:00:00`);
  return d.toLocaleDateString(`${LOCALES[lang]}-u-nu-latn`, long ? { month: 'long', year: 'numeric' } : { month: 'short' });
}

let grains = {};
export const setGrains = (g) => { grains = g || {}; };
export function grainName(key, code = lang) {
  const names = grains[key] || {};
  return names[code] || names.en || key;
}
export function grainTitle(key, code = lang) {
  const name = grainName(key, code);
  return name.charAt(0).toUpperCase() + name.slice(1);
}
