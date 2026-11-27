/* HISSA client: browser speech I/O, confirmation-first voice flow and ledger rendering. */
const $ = (selector) => document.querySelector(selector);
const micButton = $('#micButton');
const languageSelect = $('#languageSelect');
const memberSelect = $('#memberSelect');
const transcriptText = $('#transcriptText');
const listeningStatus = $('#listeningStatus');
const responseText = $('#responseText');
const pendingCard = $('#pendingCard');
const pendingSummary = $('#pendingSummary');
const manualInput = $('#manualInput');

let recognition = null;
let listening = false;
let pendingDraft = null;
let lastSpokenResponse = '';
let latestState = null;

const speechLocales = { en: 'en-IN', hi: 'hi-IN', bho: 'hi-IN', mr: 'mr-IN' };
const languageNames = { en: 'English', hi: 'Hindi', bho: 'Bhojpuri', mr: 'Marathi' };
// Marathi shares the Devanagari script with Hindi, so a Hindi voice is the next-best way to read it.
const voiceFallbacks = { mr: ['hi'] };
const voiceNotice = $('#voiceNotice');

// Spoken/UI messages generated in the browser, kept in the response language.
const ui = {
  en: {
    heard: 'I heard you.',
    yesNo: 'Please say yes to confirm this collection, or no to cancel it.',
    cancelled: 'No entry was saved. You can try again whenever you are ready.',
    resetDone: 'The demo has been reset. Official demo records stay unchanged.',
    saveFailed: 'I could not save this entry. Please check the details and try again.',
    serviceDown: 'I could not reach the demo service. Please check that the app is running.',
  },
  hi: {
    heard: 'मैंने आपको सुना।',
    yesNo: 'इस राशन प्राप्ति की पुष्टि के लिए हाँ कहें, या रद्द करने के लिए नहीं कहें।',
    cancelled: 'कोई नई प्रविष्टि दर्ज नहीं की गई। आप चाहें तो दोबारा बोल सकते हैं।',
    resetDone: 'डेमो रीसेट हो गया है। सरकारी डेमो रिकॉर्ड वैसे ही रहेंगे।',
    saveFailed: 'मैं यह प्रविष्टि दर्ज नहीं कर पाया। कृपया जानकारी जाँचकर फिर कोशिश करें।',
    serviceDown: 'डेमो सेवा से संपर्क नहीं हो पाया। कृपया जाँचें कि ऐप चल रहा है।',
  },
  bho: {
    heard: 'हम रउरा बात सुननी।',
    yesNo: 'एह राशन मिलला के पुष्टि खातिर हाँ कहीं, भा रद्द करे खातिर ना कहीं।',
    cancelled: 'कवनो नया जानकारी दर्ज नइखे भइल। रउरा फेर से कोशिश कर सकत बानी।',
    resetDone: 'डेमो रीसेट हो गइल बा। सरकारी डेमो रिकॉर्ड जस के तस रही।',
    saveFailed: 'हम ई जानकारी दर्ज ना कर पवनी। कृपया जाँच के फेर कोशिश करीं।',
    serviceDown: 'डेमो सेवा से संपर्क ना हो पाइल। कृपया देखीं कि ऐप चलत बा कि ना।',
  },
  mr: {
    heard: 'मी तुमचे बोलणे ऐकले.',
    yesNo: 'या रेशन नोंदीची पुष्टी करण्यासाठी हो म्हणा, किंवा रद्द करण्यासाठी नाही म्हणा.',
    cancelled: 'नवीन नोंद जतन केलेली नाही. तुम्ही पुन्हा प्रयत्न करू शकता.',
    resetDone: 'डेमो रीसेट झाला आहे. अधिकृत डेमो नोंदी तशाच राहतील.',
    saveFailed: 'मी ही नोंद जतन करू शकलो नाही. कृपया माहिती तपासून पुन्हा प्रयत्न करा.',
    serviceDown: 'डेमो सेवेशी संपर्क होऊ शकला नाही. कृपया ॲप सुरू आहे का ते तपासा.',
  },
};
const t = (key) => (ui[languageSelect.value] || ui.hi)[key];

const grainNames = {
  rice: { en: 'Rice', hi: 'चावल', bho: 'चावल', mr: 'तांदूळ' },
  wheat: { en: 'Wheat', hi: 'गेहूँ', bho: 'गेहूँ', mr: 'गहू' },
};

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (character) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);
}

function setStatus(message, mode = 'ready') {
  listeningStatus.textContent = message;
  micButton.classList.toggle('listening', mode === 'listening');
  micButton.querySelector('.mic-button-text').textContent = mode === 'listening' ? 'LISTENING…' : 'TAP TO SPEAK';
  micButton.setAttribute('aria-label', mode === 'listening' ? 'Listening. Tap to stop' : 'Start speaking');
}

function speechLocale() {
  return speechLocales[languageSelect.value] || 'hi-IN';
}

// ---- Text-to-speech -------------------------------------------------------------------
// A voice only reads scripts it supports: a Hindi/Marathi voice skips Latin words and speaks just
// the digits, and Chrome loads its voice list asynchronously. So we wait for the list, choose a
// voice that really supports the response language, and say so on screen when we have to fall back.
let availableVoices = [];
let speakRequest = 0;

function refreshVoices() {
  if ('speechSynthesis' in window) availableVoices = window.speechSynthesis.getVoices();
}

function voicesReady() {
  return new Promise((resolve) => {
    refreshVoices();
    if (availableVoices.length) return resolve();
    const finish = () => { refreshVoices(); resolve(); };
    window.speechSynthesis.addEventListener('voiceschanged', finish, { once: true });
    setTimeout(finish, 1500);
  });
}

const normaliseLang = (lang) => String(lang || '').toLowerCase().replace('_', '-');

function findVoice(locale) {
  const wanted = normaliseLang(locale);
  const sameLanguage = availableVoices.filter((voice) => normaliseLang(voice.lang).split('-')[0] === wanted.split('-')[0]);
  return sameLanguage.find((voice) => normaliseLang(voice.lang) === wanted) || sameLanguage[0] || null;
}

function pickVoice(language) {
  const native = findVoice(speechLocales[language] || 'hi-IN');
  if (native) return { voice: native, native: true };
  for (const code of voiceFallbacks[language] || []) {
    const fallback = findVoice(`${code}-IN`);
    if (fallback) return { voice: fallback, native: false };
  }
  return null;
}

const marathiWords = ('शून्य एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस '
  + 'एकवीस बावीस तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस एकतीस बत्तीस तेहतीस चौतीस पस्तीस छत्तीस सदतीस अडतीस एकोणचाळीस चाळीस '
  + 'एक्केचाळीस बेचाळीस त्रेचाळीस चव्वेचाळीस पंचेचाळीस सेहेचाळीस सत्तेचाळीस अठ्ठेचाळीस एकोणपन्नास पन्नास '
  + 'एकावन्न बावन्न त्रेपन्न चोपन्न पंचावन्न छप्पन्न सत्तावन्न अठ्ठावन्न एकोणसाठ साठ '
  + 'एकसष्ट बासष्ट त्रेसष्ट चौसष्ट पासष्ट सहासष्ट सदुसष्ट अडुसष्ट एकोणसत्तर सत्तर '
  + 'एक्काहत्तर बाहत्तर त्र्याहत्तर चौऱ्याहत्तर पंच्याहत्तर शहात्तर सत्त्याहत्तर अठ्ठ्याहत्तर एकोणऐंशी ऐंशी '
  + 'एक्क्याऐंशी ब्याऐंशी त्र्याऐंशी चौऱ्याऐंशी पंच्याऐंशी शहाऐंशी सत्त्याऐंशी अठ्ठ्याऐंशी एकोणनव्वद नव्वद '
  + 'एक्क्याण्णव ब्याण्णव त्र्याण्णव चौऱ्याण्णव पंच्याण्णव शहाण्णव सत्त्याण्णव अठ्ठ्याण्णव नव्व्याण्णव शंभर').split(' ');

// Used only when a Hindi voice reads Marathi, so numbers are still said the Marathi way.
function marathiNumbersToWords(text) {
  return text.replace(/\d+(?:\.\d+)?/g, (match) => {
    const [whole, fraction] = match.split('.');
    if (Number(whole) > 100) return match;
    const spoken = marathiWords[Number(whole)];
    if (!fraction) return spoken;
    return `${spoken} पूर्णांक ${[...fraction].map((digit) => marathiWords[Number(digit)]).join(' ')}`;
  });
}

function splitSentences(message) {
  try {
    return message.split(new RegExp('(?<=[।?!])\\s+|(?<=\\.)\\s+')).filter(Boolean);
  } catch (error) {
    return [message];
  }
}

function showVoiceNotice(message) {
  voiceNotice.textContent = message || '';
  voiceNotice.classList.toggle('hidden', !message);
}

async function speak(message) {
  lastSpokenResponse = message || '';
  if (!('speechSynthesis' in window) || !lastSpokenResponse) return;
  const language = languageSelect.value;
  const request = ++speakRequest;
  await voicesReady();
  if (request !== speakRequest) return;

  const plan = pickVoice(language);
  const english = pickVoice('en');
  showVoiceNotice('');
  if (language !== 'en' && !plan) {
    showVoiceNotice(`No ${languageNames[language]} (or Hindi) voice is installed on this device, so HISSA cannot read this aloud. The text above is the full reply. Install a Hindi or Marathi voice in your device's speech settings to hear it.`);
    return;
  }
  if (language === 'mr' && plan && !plan.native) {
    showVoiceNotice('No Marathi voice is installed on this device, so HISSA is reading Marathi with a Hindi voice. For fully native Marathi speech, install a Marathi voice in your device settings.');
  }

  window.speechSynthesis.cancel();
  for (const sentence of splitSentences(lastSpokenResponse)) {
    // Replies are written in the selected language; an English fragment (such as an error) gets an English voice.
    const isEnglishFragment = language !== 'en' && !/[\u0900-\u097F]/.test(sentence);
    const choice = isEnglishFragment ? english : plan;
    let text = sentence;
    if (language === 'mr' && !isEnglishFragment && plan && !plan.native) text = marathiNumbersToWords(text);
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = choice ? choice.voice.lang : (isEnglishFragment ? 'en-IN' : speechLocale());
    if (choice) utterance.voice = choice.voice;
    utterance.rate = 0.92;
    utterance.pitch = 1;
    window.speechSynthesis.speak(utterance);
  }
}

function setResponse(message, shouldSpeak = true) {
  responseText.textContent = message;
  lastSpokenResponse = message;
  if (shouldSpeak) speak(message);
}

function getYesNo(text) {
  const value = (text || '').toLowerCase().replace(/[.,!?।]/g, ' ').replace(/\s+/g, ' ').trim();
  const tokens = value.split(' ');
  const hasAny = (terms) => terms.some((term) => (term.includes(' ') ? ` ${value} `.includes(` ${term} `) : tokens.includes(term)));
  const yesTerms = ['yes', 'yeah', 'yep', 'ok', 'okay', 'confirm', 'haan', 'han', 'ji', 'हाँ', 'हां', 'हा', 'हांजी', 'हाँजी', 'जी', 'ठीक', 'ठीक है', 'सही', 'कर दो', 'दर्ज करो', 'हो', 'होय', 'बरं'];
  const noTerms = ['no', 'nope', 'nahi', 'nahin', 'cancel', 'नहीं', 'नही', 'ना', 'नाही', 'नको', 'मत', 'रद्द'];
  // Check "no" first so phrases like "ठीक नहीं" are never read as consent to save.
  if (hasAny(noTerms)) return false;
  if (hasAny(yesTerms)) return true;
  return null;
}

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Something went wrong. Please try again.');
  return data;
}

async function runTranscript(rawText) {
  const text = (rawText || '').trim();
  if (!text) return;
  transcriptText.textContent = text;
  setStatus('Processing your words…');

  if (pendingDraft) {
    const decision = getYesNo(text);
    if (decision === true) {
      await confirmPending();
      return;
    }
    if (decision === false) {
      clearPending();
      setStatus('No entry was saved. You can try another request.');
      setResponse(t('cancelled'));
      return;
    }
    setStatus('I need a clear yes or no before saving.');
    setResponse(t('yesNo'));
    return;
  }

  try {
    const data = await postJson('/api/command', {
      transcript: text,
      member_id: memberSelect.value,
      language: languageSelect.value
    });
    latestState = data.state;
    renderState(latestState);
    setResponse(data.response || t('heard'));
    if (data.intent === 'confirm_collection' && data.draft) {
      pendingDraft = data.draft;
      renderPending(pendingDraft);
      setStatus('Please confirm before this is added to the shared account.');
    } else if (data.intent === 'balance') {
      setStatus('Balance explained. You can ask another question.');
    } else if (data.intent === 'unknown') {
      setStatus('Try a short sentence. For example, say a quantity and grain.');
    } else {
      setStatus('Done. You can keep talking to HISSA.');
    }
  } catch (error) {
    setStatus('I could not reach the demo service. Check that the app is running.');
    setResponse(t('serviceDown'));
  }
}

function clearPending() {
  pendingDraft = null;
  pendingCard.classList.add('hidden');
}

function renderPending(draft) {
  const language = draft.language || languageSelect.value;
  const rows = draft.items.map((item) => {
    const names = grainNames[item.commodity];
    const local = names[language === 'en' ? 'hi' : language] || names.hi;
    return `<li><strong>${escapeHtml(Number(item.quantity).toLocaleString('en-IN', { maximumFractionDigits: 3 }))} kg</strong> ${escapeHtml(names.en)} / ${escapeHtml(local)}</li>`;
  }).join('');
  pendingSummary.innerHTML = `<ul class="pending-items">${rows}</ul>`
    + `<dl class="pending-meta"><div><dt>Location</dt><dd>${escapeHtml(draft.location)}</dd></div>`
    + `<div><dt>Household member</dt><dd>${escapeHtml(draft.member_name)}</dd></div></dl>`;
  pendingCard.classList.remove('hidden');
}

async function confirmPending() {
  if (!pendingDraft) return;
  try {
    setStatus('Saving your confirmed collection…');
    const data = await postJson('/api/confirm', { draft: pendingDraft });
    clearPending();
    latestState = data.state;
    renderState(latestState);
    setResponse(data.response);
    setStatus('Collection saved as family-reported. Review any flagged difference below.');
  } catch (error) {
    setStatus(`The entry was not saved. ${error.message || ''}`.trim());
    setResponse(t('saveFailed'));
  }
}

function kg(value) {
  return `${Number(value || 0).toLocaleString('en-IN', { maximumFractionDigits: 1 })} kg`;
}

function renderBalance(commodity, prefix) {
  const balance = latestState.balances[commodity];
  const remaining = balance.official_remaining;
  const entitlement = balance.entitlement;
  const width = entitlement > 0 ? Math.max(0, Math.min(100, (remaining / entitlement) * 100)) : 0;
  $(`#${prefix}Official`).innerHTML = `${Number(remaining).toLocaleString('en-IN')} <small>kg</small>`;
  $(`#${prefix}Issued`).textContent = `${kg(balance.official_issued)} recorded`;
  $(`#${prefix}Reported`).textContent = kg(balance.family_reported_remaining);
  $(`#${prefix}OfficialBar`).style.width = `${width}%`;
}

function compareReport(report) {
  const official = latestState.official_transactions.find((row) =>
    row.commodity === report.commodity && row.location.toLowerCase() === report.location.toLowerCase() &&
    Math.abs(new Date(row.transaction_date) - new Date(report.transaction_date)) <= 2 * 24 * 60 * 60 * 1000
  );
  if (!official) return { label: 'Awaiting official match', detail: 'Family-reported · Unverified', difference: null };
  const difference = Math.abs(Number(official.quantity) - Number(report.quantity));
  if (difference < 0.001) return { label: 'Amounts match', detail: 'Still a demo comparison', difference: 0 };
  return { label: `${kg(difference)} difference to verify`, detail: 'Possible mismatch · Not proof of wrongdoing', difference };
}

function transactionRow(title, meta, quantity, status = '') {
  return `<div class="transaction-row"><div class="transaction-main"><strong>${escapeHtml(title)}</strong><span>${escapeHtml(meta)}</span></div><div class="transaction-meta"><strong>${escapeHtml(quantity)}</strong><span class="transaction-status">${escapeHtml(status)}</span></div></div>`;
}

function renderState(state) {
  latestState = state;
  renderBalance('rice', 'rice');
  renderBalance('wheat', 'wheat');
  const officialRows = state.official_transactions.map((row) => {
    const grain = row.commodity === 'rice' ? 'Rice' : 'Wheat';
    return transactionRow(`${grain} · ${row.location}`, `${row.transaction_date} · ${row.shop_name}`, kg(row.quantity), 'OFFICIAL DEMO');
  }).join('');
  $('#officialList').innerHTML = officialRows || '<div class="empty-ledger">No simulated official records.</div>';

  const reportedRows = state.reported_transactions.map((row) => {
    const grain = row.commodity === 'rice' ? 'Rice' : 'Wheat';
    const comparison = compareReport(row);
    return transactionRow(`${grain} · ${row.location}`, `${row.transaction_date} · Reported by ${row.member_name}`, kg(row.quantity), comparison.label.toUpperCase());
  }).join('');
  $('#reportedList').innerHTML = reportedRows || '<div class="empty-ledger">No family-reported collections yet. Speak to add one.</div>';
  $('#ledgerCount').textContent = `${state.official_transactions.length + state.reported_transactions.length} records`;

  const mismatches = state.reported_transactions.map((row) => ({ row, comparison: compareReport(row) }))
    .filter((item) => item.comparison.difference !== null && item.comparison.difference > 0);
  if (mismatches.length) {
    $('#mismatchText').textContent = mismatches.map(({ row, comparison }) => {
      const official = latestState.official_transactions.find((entry) => entry.commodity === row.commodity && entry.location.toLowerCase() === row.location.toLowerCase());
      const grain = row.commodity === 'rice' ? 'rice' : 'wheat';
      return `Family report: ${kg(row.quantity)} ${grain}. Simulated official record: ${kg(official.quantity)}. Difference: ${kg(comparison.difference)}.`;
    }).join(' ') + ' Please verify with the receipt or shop.';
    $('#mismatchBanner').classList.remove('hidden');
  } else {
    $('#mismatchBanner').classList.add('hidden');
  }
}

function createRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    $('#recognitionMode').textContent = 'Text fallback enabled';
    setStatus('This browser does not expose voice recognition. You can still test the full flow with the text fallback.');
    micButton.disabled = true;
    micButton.style.opacity = '.55';
    return null;
  }
  const instance = new SpeechRecognition();
  instance.continuous = false;
  instance.interimResults = true;
  instance.maxAlternatives = 1;
  instance.onstart = () => {
    listening = true;
    setStatus('Listening… speak one short sentence.', 'listening');
    transcriptText.textContent = 'Listening for your words…';
  };
  instance.onresult = (event) => {
    let finalText = '';
    let interimText = '';
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      const transcript = event.results[index][0].transcript;
      if (event.results[index].isFinal) finalText += transcript;
      else interimText += transcript;
    }
    transcriptText.textContent = finalText || interimText || 'Listening…';
    if (finalText.trim()) runTranscript(finalText.trim());
  };
  instance.onerror = (event) => {
    listening = false;
    const messages = {
      'not-allowed': 'Microphone access is blocked. Allow microphone permission or use the text fallback.',
      'no-speech': 'I did not hear speech. Move closer to the microphone and try again.',
      'audio-capture': 'No microphone was found. Connect a microphone or use the text fallback.',
      'network': 'The browser speech service could not connect. Try again or use the text fallback.'
    };
    setStatus(messages[event.error] || `Voice input error: ${event.error}. You can use the text fallback.`);
  };
  instance.onend = () => {
    listening = false;
    if (listeningStatus.textContent.startsWith('Listening')) setStatus('Listening stopped. You can speak again.');
    else micButton.classList.remove('listening');
  };
  return instance;
}

function startListening() {
  if (!recognition) return;
  if (listening) {
    recognition.stop();
    listening = false;
    setStatus('Listening stopped.');
    return;
  }
  recognition.lang = speechLocale();
  try {
    recognition.start();
  } catch (error) {
    setStatus('Voice input is already starting. Please try again in a moment.');
  }
}

async function loadState() {
  try {
    const response = await fetch('/api/state');
    if (!response.ok) throw new Error('Could not load demo data');
    latestState = await response.json();
    renderState(latestState);
  } catch (error) {
    setStatus('The app screen loaded, but the demo data service is unavailable.');
  }
}

micButton.addEventListener('click', startListening);
$('#manualForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  await runTranscript(manualInput.value);
  manualInput.value = '';
});
$('#confirmButton').addEventListener('click', confirmPending);
$('#cancelButton').addEventListener('click', () => {
  clearPending();
  setStatus('No entry was saved.');
  setResponse(t('cancelled'));
});
$('#replayButton').addEventListener('click', () => speak(lastSpokenResponse));
$('#resetButton').addEventListener('click', async () => {
  if (!window.confirm('Clear family-reported demo entries? Simulated official records will remain.')) return;
  try {
    clearPending();
    const response = await fetch('/api/reset', { method: 'POST' });
    const data = await response.json();
    renderState(data.state);
    setResponse(t('resetDone'));
    setStatus('Demo reset. You can record a new collection by speaking.');
  } catch (error) {
    setStatus('Could not reset the demo.');
  }
});

$('.example-command[data-example="record"]').addEventListener('click', () => {
  languageSelect.value = 'hi';
  memberSelect.value = 'ramesh';
  runTranscript('मैंने आज सूरत में 8 किलो चावल लिया है');
});
$('.example-command[data-example="multi"]').addEventListener('click', () => {
  languageSelect.value = 'en';
  memberSelect.value = 'sita';
  runTranscript('I collected 15 kgs of rice and 5 kgs of wheat today');
});
$('.example-command[data-example="balance"]').addEventListener('click', () => {
  languageSelect.value = 'bho';
  memberSelect.value = 'sita';
  runTranscript('हमार परिवार के कतना राशन बाकी बा?');
});
languageSelect.addEventListener('change', () => {
  const names = { en: 'English selected.', hi: 'हिन्दी चुनी गई है।', bho: 'भोजपुरी चुनल गइल बा।', mr: 'मराठी निवडली आहे.' };
  setStatus(names[languageSelect.value] || 'Language changed.');
  showVoiceNotice('');
});

if ('speechSynthesis' in window) {
  refreshVoices();
  window.speechSynthesis.addEventListener('voiceschanged', refreshVoices);
}
recognition = createRecognition();
loadState();
