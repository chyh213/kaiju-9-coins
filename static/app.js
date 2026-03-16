/**
 * 开局9个币 - 前端逻辑，对接 Python Flask API
 */

const API = '/api';
const ROOM_STORAGE_KEY = 'game_room';
const PLAYER_ID_KEY = 'game_player_id';

let state = null;
let selectedMachineId = null;
let toastTimer = null;
let roomChatPollTimer = null;
let roomChatPolling = false;

function getPlayerId() {
  try {
    let id = localStorage.getItem(PLAYER_ID_KEY);
    if (!id) {
      id = 'p' + Date.now() + '_' + Math.random().toString(36).slice(2, 9);
      localStorage.setItem(PLAYER_ID_KEY, id);
    }
    return id;
  } catch (_) { return 'p' + Date.now(); }
}

function getRoomStorage() {
  try {
    const s = localStorage.getItem(ROOM_STORAGE_KEY);
    return s ? JSON.parse(s) : null;
  } catch (_) { return null; }
}

function setRoomStorage(roomId, playerId) {
  try {
    if (roomId && playerId) localStorage.setItem(ROOM_STORAGE_KEY, JSON.stringify({ room_id: roomId, player_id: playerId }));
    else localStorage.removeItem(ROOM_STORAGE_KEY);
  } catch (_) {}
}

function clearRoomStorage() {
  setRoomStorage(null, null);
}

function showToast(msg, type, retryFn) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.className = 'toast show ' + (type === 'error' ? 'toast-error' : '');
  el.innerHTML = '<span class="toast-msg">' + (msg || '') + '</span>' +
    (retryFn ? '<button type="button" class="btn-retry">重试</button>' : '');
  el.querySelector('.btn-retry')?.addEventListener('click', function() {
    el.classList.remove('show');
    if (toastTimer) clearTimeout(toastTimer);
    retryFn();
  });
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(function() {
    el.classList.remove('show');
    toastTimer = null;
  }, 4500);
}

function setButtonLoading(btn, loading) {
  if (!btn) return;
  btn.disabled = loading;
  btn.classList.toggle('btn-loading', loading);
  if (loading) {
    if (!btn.dataset.originalText) btn.dataset.originalText = btn.textContent;
    btn.textContent = '';
  } else {
    if (btn.dataset.originalText) btn.textContent = btn.dataset.originalText;
  }
}

async function fetchState() {
  const room = getRoomStorage();
  let url = API + '/state';
  if (room && room.room_id && room.player_id) {
    url += '?room_id=' + encodeURIComponent(room.room_id) + '&player_id=' + encodeURIComponent(room.player_id);
  }
  const res = await fetch(url);
  if (!res.ok) {
    if (res.status === 404 && room && room.room_id) {
      clearRoomStorage();
      return fetchState();
    }
    throw new Error('获取状态失败');
  }
  const data = await res.json();
  if (data && data.room_expired) {
    clearRoomStorage();
    delete data.room_expired;
  }
  return data;
}

async function api(method, path, body) {
  const opt = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opt.body = JSON.stringify(body);
  const res = await fetch(API + path, opt);
  const data = res.ok ? await res.json() : null;
  if (!res.ok) throw new Error(data?.error || '请求失败');
  return data;
}

function showPage(pageId) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-link, .bottom-link').forEach(a => a.classList.remove('active'));
  const page = document.getElementById('page-' + pageId);
  const link = document.querySelector('.nav-link[data-page="' + pageId + '"]');
  const bottomLink = document.querySelector('.bottom-link[data-page="' + pageId + '"]');
  if (page) page.classList.add('active');
  if (link) link.classList.add('active');
  if (bottomLink) bottomLink.classList.add('active');
  if (pageId === 'multi') updateMultiJoinUrl();
}

function renderStats() {
  if (!state) return;
  const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
  set('year', state.year);
  set('month', state.month);
  set('day', state.day);
  set('coins', state.coins);
  set('attribute', state.attribute);
  set('overviewYear', state.year);
  set('overviewMonth', state.month);
  set('overviewDay', state.day);
  set('overviewDaysSurvived', state.days_survived);
  set('overviewCoins', state.coins);
  set('overviewAttribute', state.attribute);

  const badges = document.getElementById('overviewBadges');
  if (badges) {
    const parts = [];
    if (state.alliance) parts.push('<span class="badge">' + (state.alliance.is_leader ? '盟主 ' + state.alliance.members + '人' : '联盟成员') + '</span>');
    else if (state.win_streak >= 9) parts.push('<span class="badge">连胜' + state.win_streak + ' 可建盟</span>');
    if (state.has_printing_rights) parts.push('<span class="badge">已获印制权</span>');
    else if (state.election_eligible && !state.election_done) parts.push('<span class="badge">可参加选举</span>');

    // 成就徽章（使用 city_titles）
    (state.city_titles || []).forEach(function(title) {
      parts.push('<span class="badge">成就：' + title + '</span>');
    });

    badges.innerHTML = parts.join('');
  }

  const summaryEl = document.getElementById('overviewSummary');
  if (summaryEl) {
    const parts = [];
    if (state.last_month_summary) {
      parts.push('上月：' + state.last_month_summary);
    }
    if (state.last_year_summary) {
      parts.push('上年：' + state.last_year_summary);
    }
    summaryEl.innerHTML = parts.length ? '<div class="summary-text">' + parts.join('<br>') + '</div>' : '';
  }

  const achEl = document.getElementById('overviewAchievements');
  if (achEl) {
    const defs = state.achievement_defs || [];
    const unlocked = new Set(state.achievements || []);
    if (!defs.length) {
      achEl.innerHTML = '';
    } else {
      const items = defs.map(function(def) {
        const got = unlocked.has(def.id);
        const cls = got ? 'ach-row ach-got' : 'ach-row ach-locked';
        const status = got ? '已解锁' : '未解锁';
        const hint = def.hint || '';
        return '<div class="' + cls + '"><span class="ach-name">' + (def.name || def.id) +
          '</span><span class="ach-status">' + status +
          '</span><span class="ach-hint">' + hint + '</span></div>';
      }).join('');
      achEl.innerHTML = '<div class="ach-panel-title">成就一览</div>' + items;
    }
  }

  const progressEl = document.getElementById('overviewProgress');
  if (progressEl) {
    const parts = [];
    const needAttr = state.election_attribute_min - state.attribute;
    if (!state.has_printing_rights && !state.election_done) {
      if (needAttr > 0) parts.push('距选举达标还差 <strong>' + needAttr + '</strong> 属性');
      else parts.push('属性已达标，第二年起可参加选举');
    } else if (state.has_printing_rights) {
      parts.push('已获印制权');
    }
    if (!state.alliance) {
      const needWin = state.alliance_win_streak - state.win_streak;
      if (needWin > 0) parts.push('再连胜 <strong>' + needWin + '</strong> 场可建联盟');
      else if (state.win_streak >= state.alliance_win_streak) parts.push('可创建联盟');
    } else {
      parts.push('已在联盟');
    }

    // 新手体验：第1年前几天的轻量提示
    if (state.year === 1 && state.month === 1) {
      if (state.day === 1) {
        parts.push('新手提示：今天先试试【打工】，熟悉基础收入。');
      } else if (state.day === 2) {
        parts.push('新手提示：可以体验一次【氪金】，感受属性提升。');
      } else if (state.day === 3) {
        parts.push('新手提示：今天不妨在投币机下注，看一眼结算流程。');
      } else if (state.day === 4) {
        parts.push('新手提示：月底会有怪兽判定，注意属性是否接近要求。');
      }
    }
    // 选举预告：第二年起提醒一次
    if (state.year === 2 && !state.election_done) {
      parts.push('新手提示：第二年起可参加选举，属性达标后有机会拿到印制权（每日+9币）。');
    }

    progressEl.innerHTML = parts.length ? '<div class="progress-hint">' + parts.join('　·　') + '</div>' : '';
  }

  const lastEl = document.getElementById('lastWinning');
  if (lastEl && state.last_winning_machine != null) {
    const machines = state.slot_machines || [];
    const m = machines.find(x => x.id === state.last_winning_machine);
    lastEl.textContent = '上期获胜：' + (m ? m.name : 'X号机');
    lastEl.style.display = '';
  } else if (lastEl) {
    lastEl.textContent = '';
    lastEl.style.display = 'none';
  }

  const daysLeft = 31 - state.day;
  const warnHtml = (daysLeft <= 5 && daysLeft >= 0 && state.estimated_monster_requirement != null)
    ? '本月还剩 <strong>' + daysLeft + '</strong> 天，怪兽约需属性 ≥ <strong>' + state.estimated_monster_requirement + '</strong>，当前属性 <strong>' + state.attribute + '</strong>'
    : '';
  document.querySelectorAll('.month-warning').forEach(el => {
    el.innerHTML = warnHtml ? '<div class="month-warning-inner">' + warnHtml + '</div>' : '';
    el.style.display = warnHtml ? '' : 'none';
  });
}

function renderJobs() {
  const row = document.getElementById('jobRow');
  row.innerHTML = '';
  (state?.jobs || []).forEach(j => {
    const label = document.createElement('label');
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = 'job';
    radio.value = j.id;
    radio.checked = state.job === j.id;
    radio.onchange = () => setJob(j.id);
    label.appendChild(radio);
    const desc = j.attribute_gain != null ? ` ${j.name}` : ` ${j.name} (+${j.coins}币)`;
    label.appendChild(document.createTextNode(desc));
    row.appendChild(label);
  });
}

function renderFamilies() {
  const wrap = document.getElementById('familyRow');
  wrap.style.display = state?.alliance ? 'none' : 'block';
  const btns = document.getElementById('familyBtns');
  btns.innerHTML = '';
  (state?.families || []).forEach(f => {
    const btn = document.createElement('button');
    btn.textContent = f.industry;
    btn.classList.toggle('active', state.family_id === f.id);
    btn.onclick = () => setFamily(state.family_id === f.id ? null : f.id);
    btns.appendChild(btn);
  });
}

function renderSlotOptions() {
  const container = document.getElementById('slotOptions');
  container.innerHTML = '';
  const machines = state?.slot_machines || [];
  const scene = state?.slot_scene || {};
  const trafficLevels = scene.traffic_levels || [];
  const npcLines = scene.npc_lines || [];
  const selectedId = state?.today_bet?.machine_id ?? selectedMachineId;

  // 破铜铃提示
  if (state && state.bell_hint) {
    const hintEl = document.createElement('div');
    hintEl.className = 'slot-bell-hint';
    hintEl.textContent = state.bell_hint;
    container.appendChild(hintEl);
  }

  machines.forEach(m => {
    const el = document.createElement('div');
    el.className = 'slot-opt' + (selectedId === m.id ? ' selected' : '');
    el.dataset.id = m.id;
    el.onclick = () => selectMachine(m.id);
    const nameEl = document.createElement('div');
    nameEl.className = 'slot-opt-name';
    nameEl.textContent = m.name;
    el.appendChild(nameEl);
    if (trafficLevels[m.id] != null) {
      const trafficEl = document.createElement('div');
      trafficEl.className = 'slot-opt-traffic';
      trafficEl.textContent = '人流：' + trafficLevels[m.id];
      el.appendChild(trafficEl);
    }
    if (npcLines[m.id]) {
      const npcEl = document.createElement('div');
      npcEl.className = 'slot-opt-npc';
      npcEl.textContent = npcLines[m.id];
      el.appendChild(npcEl);
    }
    container.appendChild(el);
  });
}

function selectMachine(id) {
  selectedMachineId = id;
  if (window.sounds) window.sounds.click();
  renderSlotOptions();
  renderCurrentBet();
}

var SLOT_PROFIT_RATIO = 1.0;
var ALLIANCE_MULTIPLIER = 3;

function renderCurrentBet() {
  const p = document.getElementById('currentBet');
  const machines = state?.slot_machines || [];
  const bet = state?.today_bet;
  if (bet?.amount > 0) {
    const m = machines.find(x => x.id === bet.machine_id);
    p.textContent = `当前投币：${m?.name ?? bet.machine_id}，${bet.amount} 币`;
  } else if (selectedMachineId !== undefined && selectedMachineId !== null) {
    const m = machines.find(x => x.id === selectedMachineId);
    const amt = parseInt(document.getElementById('betAmount').value, 10) || 0;
    p.textContent = amt > 0 ? `将投：${m?.name} ${amt} 币，请确认` : `已选 ${m?.name}，请输入数量并确认`;
  } else {
    p.textContent = '选择一台投币机并输入数量后确认';
  }
  var fb = document.getElementById('betFeedback');
  if (!fb) return;
  var parts = [];
  if (state && state.win_streak != null && state.win_streak > 0) {
    parts.push('当前连胜 <strong>' + state.win_streak + '</strong> 场');
  }
  var amt = parseInt(document.getElementById('betAmount')?.value, 10) || 0;
  var mid = state?.today_bet?.machine_id ?? selectedMachineId;
  if (amt > 0 && mid != null && state?.coins != null && amt <= state.coins) {
    var profit = Math.floor(amt * SLOT_PROFIT_RATIO);
    if (state?.alliance?.is_leader) profit *= ALLIANCE_MULTIPLIER;
    parts.push('若中约得利润 <strong>' + profit + '</strong> 币（含本金共 ' + (amt + profit) + ' 币）');
  }
  fb.innerHTML = parts.length ? parts.join('　·　') : '';
}

function renderAllianceCreate() {
  const row = document.getElementById('allianceCreateRow');
  if (state?.can_create_alliance) {
    row.innerHTML = '<button type="button" id="createAllianceBtn">创建联盟（连胜9场）</button>';
    row.querySelector('#createAllianceBtn').onclick = createAlliance;
  } else {
    row.innerHTML = '';
  }
}

function renderLog() {
  const list = document.getElementById('logList');
  const logs = state?.log || [];
  list.innerHTML = logs.map(function(l, i) {
    var cls = 'log-item ' + l.type + (i === 0 ? ' log-item-new' : '');
    return '<div class="' + cls + '"><span class="meta">第' + l.year + '年' + l.month + '月' + l.day + '日</span> ' + l.msg + '</div>';
  }).join('');
  list.scrollTop = list.scrollHeight;
}

function refreshUI() {
  const amount = document.getElementById('betAmount');
  amount.max = state?.coins ?? 0;
  const n = parseInt(amount.value, 10);
  if (n > (state?.coins ?? 0)) amount.value = state?.coins ?? 0;
  renderStats();
  renderJobs();
  renderFamilies();
  renderSlotOptions();
  renderCurrentBet();
  renderAllianceCreate();
  renderFamilyBets();
  renderLog();

  var isRoom = state && state.mode === 'room';
  var soloPanel = document.getElementById('soloActionPanel');
  var roomPanel = document.getElementById('roomPanel');
  var roomActionPanel = document.getElementById('roomActionPanel');
  var hostActions = document.getElementById('roomHostActions');
  var dayResultPanel = document.getElementById('dayResultPanel');
  if (soloPanel) soloPanel.style.display = isRoom ? 'none' : '';
  var newGameBtn = document.getElementById('newGame');
  if (newGameBtn) newGameBtn.style.display = isRoom ? 'none' : '';
  if (roomPanel) roomPanel.style.display = isRoom ? 'block' : 'none';
  if (roomActionPanel) roomActionPanel.style.display = isRoom ? 'block' : 'none';
  if (hostActions) hostActions.style.display = (isRoom && state.is_host) ? 'block' : 'none';
  if (dayResultPanel) {
    dayResultPanel.style.display = (isRoom && state.day_result && state.day_result.length) ? 'block' : 'none';
  }
  if (isRoom) {
    startRoomChatPolling();
    renderRoomPlayers();
    renderRoomGoal();
    renderFamilyBets();
    renderRoomChat();
    renderRoomReady();
    renderDayResult();
  } else {
    stopRoomChatPolling();
  }
}

function renderFamilyBets() {
  var panel = document.getElementById('familyBetsPanel');
  if (!panel) return;
  if (!state || !state.family_bets || !state.family_bets.length) {
    panel.style.display = 'none';
    panel.innerHTML = '';
    return;
  }
  var items = state.family_bets.map(function(fam) {
    var bets = fam.bets || [];
    if (!bets.length) return '';
    // 只展示押了哪些机台，不展示具体下注数量
    var parts = bets.map(function(b) { return (b.machine_name || ''); });
    return '<li><strong>' + (fam.family_name || '') + '：</strong>' + parts.join('，') + '</li>';
  }).filter(Boolean);
  if (!items.length) {
    panel.style.display = 'none';
    panel.innerHTML = '';
    return;
  }
  panel.innerHTML = '<h3>四大家族今日下注</h3><ul>' + items.join('') + '</ul>';
  panel.style.display = '';
}

function startRoomChatPolling() {
  if (roomChatPollTimer) return;
  roomChatPollTimer = setInterval(async function() {
    if (roomChatPolling) return;
    if (!state || state.mode !== 'room') return;
    roomChatPolling = true;
    try {
      const newState = await fetchState();
      if (!newState || newState.mode !== 'room') return;
      const oldChat = state.chat || [];
      const newChat = newState.chat || [];
      const oldLen = oldChat.length;
      const newLen = newChat.length;
      const oldLastTs = oldLen ? oldChat[oldLen - 1].ts : null;
      const newLastTs = newLen ? newChat[newLen - 1].ts : null;
      if (newLen !== oldLen || newLastTs !== oldLastTs) {
        // 只更新与聊天与相关的部分，避免打断本地输入
        state.chat = newChat;
        renderRoomChat();
      }
    } catch (e) {
      // 静默失败即可，避免打扰玩家
    } finally {
      roomChatPolling = false;
    }
  }, 4000);
}

function stopRoomChatPolling() {
  if (roomChatPollTimer) {
    clearInterval(roomChatPollTimer);
    roomChatPollTimer = null;
    roomChatPolling = false;
  }
}

function renderRoomPlayers() {
  var el = document.getElementById('roomPlayers');
  if (!el || !state) return;
  var meId = state.player_id;
  var players = state.players || [];
  var html = '';
  players.forEach(function(p) {
    var cls = 'room-player-tag' + (p.ready ? ' ready' : '') + (p.is_host ? ' host' : '');
    html += '<span class="' + cls + '">' + (p.name || p.player_id) + ' ' + (p.coins || 0) + '币 ' + (p.attribute || 0) + '属性</span>';
  });
  html += '<span class="room-player-tag host">' + (state.player_id === state.host_id ? '我(房主)' : '我') + ' ' + (state.coins || 0) + '币 ' + (state.attribute || 0) + '属性</span>';
  el.innerHTML = html;
}

function renderRoomGoal() {
  var el = document.getElementById('roomGoal');
  if (!el || !state) return;
  var required = state.monster_required ?? state.estimated_monster_requirement;
  if (!required) { el.textContent = ''; return; }
  var myAttr = state.attribute || 0;
  var maxAttr = myAttr;
  (state.players || []).forEach(function(p) {
    if ((p.attribute || 0) > maxAttr) maxAttr = p.attribute || 0;
  });
  var diffSelf = required - myAttr;
  var diffMax = required - maxAttr;
  var parts = [];
  parts.push('本月怪兽约需属性 ≥ ' + required);
  if (diffSelf > 0) parts.push('你还差 ' + diffSelf);
  else parts.push('你已达标');
  if (maxAttr !== myAttr) {
    if (diffMax > 0) parts.push('本局最高属性还差 ' + diffMax);
    else parts.push('本局已有玩家达标');
  }
  el.textContent = parts.join(' · ');
}

function renderRoomChat() {
  var el = document.getElementById('roomChatList');
  if (!el || !state) return;
  var chat = state.chat || [];
  el.innerHTML = chat.slice(-50).map(function(c) {
    return '<div class="chat-msg">' + (c.name || c.player_id) + ': ' + (c.text || '') + '</div>';
  }).join('');
  el.scrollTop = el.scrollHeight;
}

function renderRoomReady() {
  var el = document.getElementById('roomReadyStatus');
  if (!el || !state) return;
  var others = state.players || [];
  var allReady = state.ready && others.every(function(p) { return !!p.ready; });
  var text;
  if (!state.ready) {
    text = '你尚未准备';
  } else if (allReady && state.is_host) {
    text = '全员已准备，可提交结算';
  } else if (allReady && !state.is_host) {
    text = '全员已准备，等待房主提交';
  } else {
    text = '已准备，仍有玩家未准备';
  }
  el.textContent = text;
  var submitBtn = document.getElementById('btnSubmitDay');
  if (submitBtn) {
    submitBtn.classList.toggle('ready-submit', !!(allReady && state.is_host));
  }
}

function renderDayResult() {
  var panel = document.getElementById('dayResultPanel');
  var list = document.getElementById('dayResultList');
  if (!list || !state || !state.day_result || !state.day_result.length) return;
  list.innerHTML = state.day_result.map(function(r) {
    var line = r.name + '：' + r.coins + ' 币，' + r.attribute + ' 属性';
    if (typeof r.coins_delta === 'number' || typeof r.attribute_delta === 'number') {
      var deltas = [];
      if (r.coins_delta) deltas.push('硬币' + (r.coins_delta > 0 ? ' +' : ' ') + r.coins_delta);
      if (r.attribute_delta) deltas.push('属性' + (r.attribute_delta > 0 ? ' +' : ' ') + r.attribute_delta);
      if (deltas.length) line += '（今日' + deltas.join('，') + '）';
    }
    if (typeof r.coins_rank === 'number' || typeof r.attribute_rank === 'number') {
      var ranks = [];
      if (r.coins_rank) ranks.push('硬币第 ' + r.coins_rank + ' 名');
      if (r.attribute_rank) ranks.push('属性第 ' + r.attribute_rank + ' 名');
      if (ranks.length) line += '（本局' + ranks.join('，') + '）';
    }
    if (r.stake > 0) line += '；投币 ' + r.stake + (r.slot_won ? ' 中，+利润 ' + r.reward : ' 未中');
    return '<div class="result-row">' + line + '</div>';
  }).join('');
}

async function setJob(jobId) {
  try {
    if (state && state.mode === 'room') {
      const data = await api('POST', '/room/set-job', { room_id: state.room_id, player_id: state.player_id, job_id: jobId });
      state = data.state;
    } else {
      const data = await api('POST', '/set-job', { job_id: jobId });
      state = data.state;
    }
    refreshUI();
  } catch (e) {
    showToast(e.message || '请求失败', 'error', () => setJob(jobId));
  }
}

async function setFamily(familyId) {
  try {
    if (state && state.mode === 'room') {
      const data = await api('POST', '/room/set-family', { room_id: state.room_id, player_id: state.player_id, family_id: familyId });
      state = data.state;
    } else {
      const data = await api('POST', '/set-family', { family_id: familyId });
      state = data.state;
    }
    refreshUI();
  } catch (e) {
    showToast(e.message || '请求失败', 'error', () => setFamily(familyId));
  }
}

async function confirmBet() {
  const machineId = state?.today_bet?.machine_id ?? selectedMachineId;
  if (machineId === undefined || machineId === null) {
    showToast('请先选择一台投币机');
    return;
  }
  const amount = Math.min(parseInt(document.getElementById('betAmount').value, 10) || 0, state?.coins ?? 0);
  if (amount <= 0) {
    showToast('投币数量须大于 0');
    return;
  }
  const btn = document.getElementById('confirmBet');
  setButtonLoading(btn, true);
  try {
    if (state && state.mode === 'room') {
      const data = await api('POST', '/room/bet', { room_id: state.room_id, player_id: state.player_id, machine_id: machineId, amount });
      state = data.state;
    } else {
      const data = await api('POST', '/bet', { machine_id: machineId, amount });
      state = data.state;
    }
    selectedMachineId = null;
    refreshUI();
    if (window.sounds) window.sounds.bet();
  } catch (e) {
    showToast(e.message || '请求失败', 'error', confirmBet);
  } finally {
    setButtonLoading(btn, false);
  }
}

async function createAlliance() {
  const btn = document.querySelector('#allianceCreateRow button');
  setButtonLoading(btn, true);
  try {
    const data = await api('POST', '/create-alliance');
    state = data.state;
    refreshUI();
  } catch (e) {
    showToast(e.message || '请求失败', 'error', createAlliance);
  } finally {
    setButtonLoading(btn, false);
  }
}

async function nextDay() {
  const btn = document.getElementById('nextDay');
  setButtonLoading(btn, true);
  document.body.classList.add('loading');
  try {
    const data = await api('POST', '/next-day');
    state = data.state;
    selectedMachineId = null;
    refreshUI();
    if (window.sounds) {
      var first = (state && state.log && state.log[0]) ? state.log[0] : null;
      if (first) {
        if (first.type === 'success' && first.msg && first.msg.indexOf('投币获胜') !== -1) window.sounds.win();
        else if (first.type === 'danger' && first.msg && first.msg.indexOf('未中') !== -1) window.sounds.lose();
        else window.sounds.dayEnd();
      } else window.sounds.dayEnd();
    }
    showDayEndModal(state);
  } catch (e) {
    showToast(e.message || '请求失败', 'error', nextDay);
  } finally {
    setButtonLoading(btn, false);
    document.body.classList.remove('loading');
  }
}

async function newGame() {
  if (!confirm('确定要重新开始吗？当前进度将丢失。')) return;
  const btn = document.getElementById('newGame');
  setButtonLoading(btn, true);
  try {
    const data = await api('POST', '/reset');
    state = data;
    refreshUI();
  } catch (e) {
    showToast(e.message || '请求失败', 'error', newGame);
  } finally {
    setButtonLoading(btn, false);
  }
}

async function quickDay() {
  const btn = document.getElementById('quickDayBtn');
  setButtonLoading(btn, true);
  document.body.classList.add('loading');
  try {
    const r = await api('POST', '/set-job', { job_id: 'work' });
    if (r && r.state) state = r.state;
    const data = await api('POST', '/next-day');
    state = data.state;
    selectedMachineId = null;
    refreshUI();
    if (window.sounds) window.sounds.dayEnd();
    showDayEndModal(state);
  } catch (e) {
    showToast(e.message || '请求失败', 'error', quickDay);
  } finally {
    setButtonLoading(btn, false);
    document.body.classList.remove('loading');
  }
}

document.getElementById('betAmount').onchange = function() {
  const n = parseInt(this.value, 10);
  if (n > (state?.coins ?? 0)) this.value = state?.coins ?? 0;
  if (state?.today_bet) state.today_bet.amount = Math.min(n, state?.coins ?? 0);
  renderCurrentBet();
};

document.getElementById('confirmBet').onclick = confirmBet;
document.getElementById('nextDay').onclick = nextDay;
document.getElementById('newGame').onclick = newGame;

document.querySelectorAll('.nav-link[data-page]').forEach(a => {
  a.addEventListener('click', e => { e.preventDefault(); showPage(a.dataset.page); });
});

function updateMultiJoinUrl() {
  var el = document.getElementById('multiJoinUrl');
  if (!el) return;
  var origin = window.location.origin || (window.location.protocol + '//' + window.location.hostname + (window.location.port ? ':' + window.location.port : ''));
  el.textContent = origin;
  if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
    el.textContent = '请先用本机 IP 打开（如 http://192.168.x.x:5000），本页才会显示正确地址';
    el.classList.add('multi-join-url-warn');
  }
}
document.querySelectorAll('.bottom-link[data-page]').forEach(a => {
  a.addEventListener('click', e => { e.preventDefault(); showPage(a.dataset.page); });
});
document.querySelector('.nav-logo')?.addEventListener('click', e => { e.preventDefault(); showPage('overview'); });
document.querySelectorAll('[data-goto]').forEach(el => {
  el.addEventListener('click', e => { e.preventDefault(); showPage(el.dataset.goto); });
});

document.getElementById('themeToggle')?.addEventListener('click', function() {
  const next = document.body.classList.contains('theme-light') ? 'dark' : 'light';
  document.body.classList.toggle('theme-light', next === 'light');
  try { localStorage.setItem('game_theme', next); } catch (_) {}
});

var muteBtn = document.getElementById('muteBtn');
if (muteBtn) {
  function updateMuteIcon() {
    var on = window.sounds && !window.sounds.muted();
    muteBtn.textContent = on ? '🔊' : '🔇';
    muteBtn.title = on ? '音效开（点击关闭）' : '音效关（点击开启）';
  }
  updateMuteIcon();
  muteBtn.addEventListener('click', function() {
    if (window.sounds) window.sounds.toggle();
    updateMuteIcon();
  });
}

document.getElementById('quickDayBtn')?.addEventListener('click', function(e) {
  e.preventDefault();
  quickDay();
});

var quickDayBtn = document.getElementById('quickDayBtn');
if (quickDayBtn) {
  function updateQuickDayVisibility() {
    quickDayBtn.style.display = (state && state.mode === 'room') ? 'none' : 'block';
  }
  setInterval(updateQuickDayVisibility, 500);
}

document.getElementById('btnCreateRoom')?.addEventListener('click', async function() {
  var btn = this;
  setButtonLoading(btn, true);
  try {
    var playerId = getPlayerId();
    var data = await api('POST', '/room/create', { player_id: playerId });
    setRoomStorage(data.room_id, data.player_id);
    state = await fetchState();
    refreshUI();
    var urlHint = (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
      ? ' 请让好友用本机 IP 打开（如 http://192.168.x.x:5000）后再输入邀请码。'
      : ' 让好友在浏览器打开 ' + window.location.origin + ' 后点「邀请码加入」并输入下方邀请码。';
    showToast('房间已创建，邀请码：' + data.invite_code + urlHint, 'info');
    showPage('daily');
  } catch (e) {
    showToast(e.message || '创建失败', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
});

document.getElementById('btnJoinByCode')?.addEventListener('click', async function() {
  var code = (document.getElementById('inviteCodeInput')?.value || '').trim();
  if (!code) { showToast('请输入邀请码'); return; }
  var btn = this;
  setButtonLoading(btn, true);
  try {
    var playerId = getPlayerId();
    var data = await api('POST', '/room/join-by-code', { invite_code: code, player_id: playerId });
    setRoomStorage(data.room_id, data.player_id);
    state = await fetchState();
    refreshUI();
    showToast('已加入房间');
    showPage('daily');
  } catch (e) {
    showToast(e.message || '加入失败', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
});

document.getElementById('btnMatch')?.addEventListener('click', async function() {
  var listEl = document.getElementById('matchRoomList');
  if (!listEl) return;
  try {
    var data = await api('GET', '/room/list');
    var rooms = data.rooms || [];
    if (!rooms.length) { listEl.innerHTML = '<p class="multi-hint">暂无有空位的房间，请创建房间。</p>'; return; }
    listEl.innerHTML = rooms.map(function(r) {
      return '<div class="room-item">房间 ' + (r.invite_code || r.room_id) + '（' + (r.players || 0) + '/9人）<button type="button" data-room-id="' + r.room_id + '">加入</button></div>';
    }).join('');
    listEl.querySelectorAll('button[data-room-id]').forEach(function(b) {
      b.onclick = function() {
        var roomId = b.dataset.roomId;
        api('POST', '/room/join', { room_id: roomId, player_id: getPlayerId() }).then(function(data) {
          setRoomStorage(data.room_id, data.player_id);
          return fetchState();
        }).then(function(s) {
          state = s;
          refreshUI();
          showToast('已加入房间');
          showPage('daily');
        }).catch(function(e) { showToast(e.message || '加入失败', 'error'); });
      };
    });
  } catch (e) {
    listEl.innerHTML = '<p class="multi-hint">获取列表失败</p>';
  }
});

document.getElementById('btnReady')?.addEventListener('click', async function() {
  if (!state || state.mode !== 'room') return;
  var btn = this;
  setButtonLoading(btn, true);
  try {
    var data = await api('POST', '/room/ready', { room_id: state.room_id, player_id: state.player_id, ready: !state.ready });
    state = data.state;
    refreshUI();
    showToast(state.ready ? '已准备' : '已取消准备');
  } catch (e) {
    showToast(e.message || '操作失败', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
});

document.getElementById('btnSubmitDay')?.addEventListener('click', async function() {
  if (!state || state.mode !== 'room' || !state.is_host) return;
  var btn = this;
  setButtonLoading(btn, true);
  try {
    var data = await api('POST', '/room/submit-day', { room_id: state.room_id, player_id: state.player_id });
    state = data.state;
    refreshUI();
    showToast('本日已结算');
  } catch (e) {
    showToast(e.message || '提交失败', 'error');
  } finally {
    setButtonLoading(btn, false);
  }
});

document.getElementById('btnChatSend')?.addEventListener('click', sendRoomChat);
document.getElementById('roomChatInput')?.addEventListener('keydown', function(e) {
  if (e.key === 'Enter') sendRoomChat();
});

function sendRoomChat() {
  if (!state || state.mode !== 'room') return;
  var input = document.getElementById('roomChatInput');
  var text = (input && input.value || '').trim();
  if (!text) return;
  api('POST', '/room/chat', { room_id: state.room_id, player_id: state.player_id, text: text }).then(function() {
    input.value = '';
    return fetchState();
  }).then(function(s) { state = s; renderRoomChat(); }).catch(function(e) { showToast(e.message, 'error'); });
}

document.getElementById('btnLeaveRoom')?.addEventListener('click', function() {
  if (!confirm('确定离开房间？')) return;
  clearRoomStorage();
  fetchState().then(function(s) {
    state = s;
    refreshUI();
    showPage('overview');
    showToast('已离开房间');
  }).catch(function(e) { showToast(e.message, 'error'); });
});

function openSettingsModal() {
  const cfg = state?.pending_config || state?.base_config || {};
  const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val ?? ''; };
  set('settingStartCoins', cfg.start_coins);
  set('settingStartAttribute', cfg.start_attribute);
  set('settingPayAttributeGain', cfg.pay_attribute_gain);
  set('settingElectionAttrMin', cfg.election_attribute_min);
  set('settingMonsterFirstMonth', cfg.monster_first_month_required);
  set('settingMonsterIncMin', cfg.monster_month_inc_min);
  set('settingMonsterIncMax', cfg.monster_month_inc_max);
  // 记录当前基础配置，供难度预设在此基础上调整
  window.__baseConfigSnapshot = cfg;
  const overlay = document.getElementById('settingsModal');
  if (overlay) { overlay.classList.remove('hidden'); overlay.setAttribute('aria-hidden', 'false'); }
}

function closeSettingsModal() {
  const overlay = document.getElementById('settingsModal');
  if (overlay) { overlay.classList.add('hidden'); overlay.setAttribute('aria-hidden', 'true'); }
}

document.getElementById('settingsBtn')?.addEventListener('click', function(e) {
  e.preventDefault();
  openSettingsModal();
});

document.getElementById('settingsCloseBtn')?.addEventListener('click', closeSettingsModal);

document.getElementById('settingsModal')?.addEventListener('click', function(e) {
  if (e.target.id === 'settingsModal') closeSettingsModal();
});

document.getElementById('settingsSaveBtn')?.addEventListener('click', async function() {
  const get = (id) => parseInt(document.getElementById(id)?.value, 10);
  const payload = {
    start_coins: get('settingStartCoins'),
    start_attribute: get('settingStartAttribute'),
    pay_attribute_gain: get('settingPayAttributeGain'),
    election_attribute_min: get('settingElectionAttrMin'),
    monster_first_month_required: get('settingMonsterFirstMonth'),
    monster_month_inc_min: get('settingMonsterIncMin'),
    monster_month_inc_max: get('settingMonsterIncMax'),
  };
  if (payload.start_coins < 0 || payload.start_attribute < 1) {
    showToast('初始硬币≥0、初始属性≥1');
    return;
  }
  try {
    const data = await api('POST', '/set-config', payload);
    state = data.state;
    closeSettingsModal();
    showToast('已保存，下次新游戏时生效', 'info');
  } catch (err) {
    showToast(err.message || '保存失败', 'error');
  }
});

// 难度预设：在当前基础配置上应用不同风格参数
function applyDifficultyPreset(id) {
  const cfg = window.__baseConfigSnapshot || (state?.base_config || {});
  const get = (k, def) => (typeof cfg[k] === 'number' ? cfg[k] : def);
  let startCoins = get('start_coins', 9);
  let startAttr = get('start_attribute', 100);
  let payGain = get('pay_attribute_gain', 9);
  let electMin = get('election_attribute_min', 200);
  let monsterFirst = get('monster_first_month_required', 222);
  let incMin = get('monster_month_inc_min', 99);
  let incMax = get('monster_month_inc_max', 166);

  if (id === 'easy') {
    // 新手小镇：怪兽温和，起步稍富裕
    startCoins += 3;
    startAttr += 20;
    payGain += 2;
    monsterFirst = Math.max(0, monsterFirst - 40);
    incMin = Math.max(0, Math.floor(incMin * 0.8));
    incMax = Math.max(incMin + 1, Math.floor(incMax * 0.8));
  } else if (id === 'gambler') {
    // 赌徒之城：收益高但怪兽更凶
    startCoins += 1;
    startAttr = Math.max(1, startAttr - 10);
    payGain += 3;
    monsterFirst += 20;
    incMin = Math.floor(incMin * 1.1);
    incMax = Math.floor(incMax * 1.15);
  } else if (id === 'hard') {
    // 怪兽实习日：开局普通，但怪兽增长更快，适合挑战
    monsterFirst += 30;
    incMin = Math.floor(incMin * 1.25);
    incMax = Math.floor(incMax * 1.3);
  }

  const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
  set('settingStartCoins', startCoins);
  set('settingStartAttribute', startAttr);
  set('settingPayAttributeGain', payGain);
  set('settingElectionAttrMin', electMin);
  set('settingMonsterFirstMonth', monsterFirst);
  set('settingMonsterIncMin', incMin);
  set('settingMonsterIncMax', incMax);
}

document.querySelectorAll('.settings-preset-btn[data-preset]')?.forEach(btn => {
  btn.addEventListener('click', () => {
    const id = btn.getAttribute('data-preset');
    applyDifficultyPreset(id);
  });
});

function showDayEndModal(s) {
  var overlay = document.getElementById('dayEndModal');
  var body = document.getElementById('dayEndModalBody');
  if (!overlay || !body) return;
  var title = document.getElementById('dayEndModalTitle');
  if (title) title.textContent = '第 ' + (s?.year || 0) + ' 年 ' + (s?.month || 0) + ' 月 第 ' + (s?.day || 0) + ' 日 已开始';
  var endedDay = s?.day === 1 ? 30 : (s?.day || 1) - 1;
  var endedMonth = s?.day === 1 ? (s?.month === 1 ? 12 : s.month - 1) : (s?.month || 1);
  var endedYear = s?.day === 1 && s?.month === 1 ? (s?.year || 1) - 1 : (s?.year || 1);
  var all = (s && s.log) ? s.log : [];
  var logs = all.filter(function(l) {
    return l.day === endedDay && l.month === endedMonth && l.year === endedYear;
  });
  var html = '<p style="margin:0 0 0.5rem;color:var(--text-soft);">上日（第' + endedYear + '年' + endedMonth + '月' + endedDay + '日）结算：</p>';
  logs.forEach(function(l) {
    html += '<div class="modal-log-item ' + (l.type || '') + '">' + (l.msg || '') + '</div>';
  });

  // 若刚刚跨月，附加本月/本年小结
  if (s && s.day === 1) {
    if (s.last_month_summary) {
      html += '<div style="margin:0.75rem 0 0.25rem;padding-top:0.25rem;border-top:1px solid rgba(255,255,255,0.06);font-size:0.85rem;color:var(--text-soft);">';
      html += '本月小结：' + s.last_month_summary + '</div>';
    }
    if (s.last_year_summary && s.month === 1) {
      html += '<div style="margin:0.25rem 0 0;font-size:0.85rem;color:var(--text-soft);">上年小结：' + s.last_year_summary + '</div>';
    }
  }

  html += '<p style="margin:0.75rem 0 0;font-size:0.85rem;color:var(--muted);">当前硬币 ' + (s?.coins ?? 0) + ' · 属性 ' + (s?.attribute ?? 0) + '</p>';
  body.innerHTML = html;
  overlay.classList.remove('hidden');
  overlay.setAttribute('aria-hidden', 'false');
}

function closeDayEndModal() {
  var overlay = document.getElementById('dayEndModal');
  if (!overlay) return;
  overlay.classList.add('hidden');
  overlay.setAttribute('aria-hidden', 'true');
}

document.getElementById('dayEndModalClose')?.addEventListener('click', function() {
  closeDayEndModal();
  if (state && state.current_event) showEventModal(state.current_event);
});
document.getElementById('dayEndModal')?.addEventListener('click', function(e) {
  if (e.target === this) {
    closeDayEndModal();
    if (state && state.current_event) showEventModal(state.current_event);
  }
});

function showEventModal(evt) {
  var overlay = document.getElementById('eventModal');
  var titleEl = document.getElementById('eventModalTitle');
  var descEl = document.getElementById('eventModalDesc');
  var optsEl = document.getElementById('eventModalOptions');
  if (!overlay || !evt) return;
  if (titleEl) titleEl.textContent = evt.title || '事件';
  if (descEl) descEl.textContent = evt.desc || '';
  optsEl.innerHTML = '';
  (evt.options || []).forEach(function(opt) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'event-opt-btn';
    btn.textContent = opt.text || opt.id;
    btn.dataset.optionId = opt.id;
    btn.onclick = function() { chooseEventOption(opt.id); };
    optsEl.appendChild(btn);
  });
  overlay.classList.remove('hidden');
  overlay.setAttribute('aria-hidden', 'false');
}

function closeEventModal() {
  var overlay = document.getElementById('eventModal');
  if (!overlay) return;
  overlay.classList.add('hidden');
  overlay.setAttribute('aria-hidden', 'true');
}

async function chooseEventOption(optionId) {
  try {
    var data = await api('POST', '/event-choose', { option_id: optionId });
    state = data.state;
    closeEventModal();
    refreshUI();
    var logs = state.log || [];
    var lastLog = logs.length ? logs[logs.length - 1] : null;
    if (lastLog && lastLog.msg) showToast(lastLog.msg, 'success');
  } catch (e) {
    showToast(e.message || '请求失败', 'error', function() { chooseEventOption(optionId); });
  }
}

(function applyTheme() {
  try {
    const t = localStorage.getItem('game_theme');
    if (t === 'light') document.body.classList.add('theme-light');
  } catch (_) {}
})();

(async function init() {
  try {
    state = await fetchState();
    refreshUI();
    if (state && state.current_event) showEventModal(state.current_event);
  } catch (e) {
    document.body.innerHTML = '<p style="padding:2rem;text-align:center;">无法连接后端，请先运行: python app.py</p>';
  }
})();
