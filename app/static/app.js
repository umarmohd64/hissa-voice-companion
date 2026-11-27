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
const memberNames = { ramesh: 'Ramesh Kumar', sita: 'Sita Devi' };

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

function speak(message) {
  lastSpokenResponse = message || '';
  if (!('speechSynthesis' in window) || !lastSpokenResponse) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(lastSpokenResponse);
  utterance.lang = speechLocale();
  utterance.rate = 0.92;
  utterance.pitch = 1;
  const voices = window.speechSynthesis.getVoices();
  const languagePrefix = utterance.lang.split('-')[0].toLowerCase();
  const preferred = voices.find((voice) => voice.lang.toLowerCase().startsWith(languagePrefix));
  if (preferred) utterance.voice = preferred;
  window.speechSynthesis.speak(utterance);
}

function setResponse(message, shouldSpeak = true) {
  responseText.textContent = message;
  lastSpokenResponse = message;
  if (shouldSpeak) speak(message);
}

function getYesNo(text) {
  const value = (text || '').toLowerCase().trim();
  const yesTerms = ['yes', 'haan', 'han', 'हाँ', 'हां', 'जी', 'ठीक', 'कर दो', 'दर्ज करो', 'हो', 'होय', 'बरं'];
  const noTerms = ['no', 'nahi', 'nahin', 'नहीं', 'ना', 'रद्द', 'cancel', 'नको'];
  if (yesTerms.some((term) => value.includes(term))) return true;
  if (noTerms.some((term) => value.includes(term))) return false;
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
      pendingDraft = null;
      pendingCard.classList.add('hidden');
      setStatus('No entry was saved. You can try another request.');
      const cancelMessages = { en: 'No entry was saved. You can try again whenever you are ready.', hi: 'कोई नई प्रविष्टि दर्ज नहीं की गई। आप फिर से कोशिश कर सकते हैं।', bho: 'कवनो नया जानकारी दर्ज नइखे भइल। रउआ फेर से कोशिश कर सकत बानी।', mr: 'नवीन नोंद जतन केलेली नाही. तुम्ही पुन्हा प्रयत्न करू शकता.' };
      setResponse(cancelMessages[languageSelect.value] || cancelMessages.hi);
      return;
    }
    const prompt = 'Please say yes to confirm this collection, or no to cancel it.';
    setStatus('I need a clear yes or no before saving.');
    setResponse(prompt);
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
    setResponse(data.response || 'I heard you.');
    if (data.intent === 'confirm_collection' && data.draft) {
      pendingDraft = data.draft;
      const grain = data.draft.commodity === 'rice' ? 'Rice / चावल' : 'Wheat / गेहूँ';
      pendingSummary.textContent = `${data.draft.quantity} kg ${grain} · ${data.draft.location} · ${data.draft.member_name}`;
      pendingCard.classList.remove('hidden');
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
    setResponse(error.message || 'Please try again.');
  }
}

async function confirmPending() {
  if (!pendingDraft) return;
  try {
    setStatus('Saving your confirmed collection…');
    const data = await postJson('/api/confirm', { draft: pendingDraft });
    pendingDraft = null;
    pendingCard.classList.add('hidden');
    latestState = data.state;
    renderState(latestState);
    setResponse(data.response);
    setStatus('Collection saved as family-reported. Review any flagged difference below.');
  } catch (error) {
    setStatus('The entry was not saved. Please check the details and try again.');
    setResponse(error.message || 'Unable to save this entry.');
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
    const { row, comparison } = mismatches[0];
    const official = latestState.official_transactions.find((entry) => entry.commodity === row.commodity && entry.location === row.location);
    const grain = row.commodity === 'rice' ? 'rice' : 'wheat';
    $('#mismatchText').textContent = `Family report: ${kg(row.quantity)} ${grain}. Simulated official record: ${kg(official.quantity)}. Difference: ${kg(comparison.difference)}. Please verify with the receipt or shop.`;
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
  pendingDraft = null;
  pendingCard.classList.add('hidden');
  setStatus('No entry was saved.');
  setResponse('कोई नई प्रविष्टि दर्ज नहीं की गई। आप फिर से कोशिश कर सकते हैं।');
});
$('#replayButton').addEventListener('click', () => speak(lastSpokenResponse));
$('#resetButton').addEventListener('click', async () => {
  if (!window.confirm('Clear family-reported demo entries? Simulated official records will remain.')) return;
  try {
    pendingDraft = null;
    pendingCard.classList.add('hidden');
    const response = await fetch('/api/reset', { method: 'POST' });
    const data = await response.json();
    renderState(data.state);
    setResponse('डेमो रीसेट हो गया है। सरकारी डेमो रिकॉर्ड वैसे ही रहेंगे।');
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
$('.example-command[data-example="balance"]').addEventListener('click', () => {
  languageSelect.value = 'bho';
  memberSelect.value = 'sita';
  runTranscript('हमार परिवार के कतना राशन बाकी बा?');
});
languageSelect.addEventListener('change', () => {
  const names = { en: 'English selected.', hi: 'हिन्दी चुनी गई है।', bho: 'भोजपुरी चुनल गइल बा।', mr: 'मराठी निवडली आहे.' };
  setStatus(names[languageSelect.value] || 'Language changed.');
});

recognition = createRecognition();
loadState();
