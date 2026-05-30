/**
 * 都市伝説：帰れない夜道 (Urban Legend: Midnight Road)
 * Horror Game Engine and Logic File
 */

// --- GAME STATE ---
let state = {
    sanity: 100,      // % (Sanity / SAN value)
    battery: 100,     // % (Flashlight battery)
    distance: 800,    // meters to safety
    flashlightOn: true,
    hasSalt: false,
    escaped: false,
    loopCount: 0,
    audioInitialized: false
};

// --- WEB AUDIO API (Creepy Sound Synth) ---
let audioCtx = null;
let humOsc = null;
let humGain = null;
let heartbeatInterval = null;

function initAudio() {
    if (state.audioInitialized) return;
    
    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        audioCtx = new AudioContext();
        
        // 1. Low Atmospheric Drone (Dread Hum)
        humOsc = audioCtx.createOscillator();
        humGain = audioCtx.createGain();
        
        humOsc.type = 'sawtooth';
        humOsc.frequency.setValueAtTime(45, audioCtx.currentTime); // Very low pitch (approx F#1)
        
        // Filter out harsh highs for a muffled sub-bass hum
        const filter = audioCtx.createBiquadFilter();
        filter.type = 'lowpass';
        filter.frequency.setValueAtTime(90, audioCtx.currentTime);
        
        humGain.gain.setValueAtTime(0.2, audioCtx.currentTime);
        
        humOsc.connect(filter);
        filter.connect(humGain);
        humGain.connect(audioCtx.destination);
        
        humOsc.start();
        
        // 2. Start Heartbeat Loop
        startHeartbeat();
        
        state.audioInitialized = true;
        console.log("Creepy Audio Synth Initialized.");
    } catch (e) {
        console.warn("Web Audio API not supported or blocked: ", e);
    }
}

// Low Heartbeat Sub-Bass thumps
function playHeartbeatSound() {
    if (!audioCtx || audioCtx.state === 'suspended') return;
    
    try {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        
        osc.type = 'sine';
        // Pitch sweep from 70Hz down to 20Hz for a deep chest thump
        osc.frequency.setValueAtTime(70, audioCtx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(20, audioCtx.currentTime + 0.25);
        
        gain.gain.setValueAtTime(0.8, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.3);
        
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        
        osc.start();
        osc.stop(audioCtx.currentTime + 0.35);
    } catch (e) {
        // Fail silently
    }
}

// Adjust heartbeat speed based on Sanity level
function startHeartbeat() {
    if (heartbeatInterval) clearInterval(heartbeatInterval);
    
    const tick = () => {
        playHeartbeatSound();
        // The lower the sanity, the faster the heartbeat ticks!
        const rate = Math.max(300, 300 + (state.sanity * 8)); // 300ms at 0 SAN, 1100ms at 100 SAN
        heartbeatInterval = setTimeout(tick, rate);
    };
    
    tick();
}

// Play loud static noise (jumpscare / damage sound)
function playScareSound() {
    if (!audioCtx || audioCtx.state === 'suspended') return;
    
    try {
        const bufferSize = audioCtx.sampleRate * 0.4; // 0.4 seconds
        const buffer = audioCtx.createBuffer(1, bufferSize, audioCtx.sampleRate);
        const data = buffer.getChannelData(0);
        
        // Generate white noise
        for (let i = 0; i < bufferSize; i++) {
            data[i] = Math.random() * 2 - 1;
        }
        
        const noiseNode = audioCtx.createBufferSource();
        noiseNode.buffer = buffer;
        
        const noiseFilter = audioCtx.createBiquadFilter();
        noiseFilter.type = 'bandpass';
        noiseFilter.frequency.setValueAtTime(400, audioCtx.currentTime);
        noiseFilter.Q.setValueAtTime(1.5, audioCtx.currentTime);
        
        // Screech pitch drop
        const screamer = audioCtx.createOscillator();
        screamer.type = 'sawtooth';
        screamer.frequency.setValueAtTime(1200, audioCtx.currentTime);
        screamer.frequency.exponentialRampToValueAtTime(80, audioCtx.currentTime + 0.4);
        
        const mainGain = audioCtx.createGain();
        mainGain.gain.setValueAtTime(0.6, audioCtx.currentTime);
        mainGain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.4);
        
        noiseNode.connect(noiseFilter);
        noiseFilter.connect(mainGain);
        screamer.connect(mainGain);
        mainGain.connect(audioCtx.destination);
        
        noiseNode.start();
        screamer.start();
        
        noiseNode.stop(audioCtx.currentTime + 0.4);
        screamer.stop(audioCtx.currentTime + 0.4);
    } catch (e) {
        // Fail silently
    }
}

// Adjust low drone volume based on sanity (more tense when sanity is low)
function updateDroneVolume() {
    if (!humGain) return;
    const targetGain = Math.max(0.1, 0.4 - (state.sanity / 300));
    humGain.gain.setValueAtTime(targetGain, audioCtx.currentTime);
}


// --- INTERACTIVE MOUSE LIGHT CONTROLLER ---
window.addEventListener('mousemove', (e) => {
    const x = (e.clientX / window.innerWidth) * 100;
    const y = (e.clientY / window.innerHeight) * 100;
    document.documentElement.style.setProperty('--mouse-x', `${x}%`);
    document.documentElement.style.setProperty('--mouse-y', `${y}%`);
});

window.addEventListener('touchmove', (e) => {
    if (e.touches.length > 0) {
        const x = (e.touches[0].clientX / window.innerWidth) * 100;
        const y = (e.touches[0].clientY / window.innerHeight) * 100;
        document.documentElement.style.setProperty('--mouse-x', `${x}%`);
        document.documentElement.style.setProperty('--mouse-y', `${y}%`);
    }
});


// --- SURVIVAL ACTIONS & EFFECTS ---

// 1. Flashlight Switch
const flashlightOverlay = document.getElementById('flashlight-overlay');
const btnFlashlight = document.getElementById('btn-flashlight-toggle');

btnFlashlight.addEventListener('click', () => {
    if (state.battery <= 0 && !state.flashlightOn) {
        alert("バッテリー切れです！点灯できません。");
        return;
    }
    
    state.flashlightOn = !state.flashlightOn;
    updateFlashlightUI();
});

function updateFlashlightUI() {
    if (state.flashlightOn && state.battery > 0) {
        flashlightOverlay.className = "flashlight-active";
        btnFlashlight.innerText = "ON";
        btnFlashlight.classList.add('active');
    } else {
        flashlightOverlay.className = "flashlight-inactive";
        btnFlashlight.innerText = "OFF";
        btnFlashlight.classList.remove('active');
        state.flashlightOn = false;
    }
}

// Trigger screen damage / horror animations
function triggerScareEffects(hasShake = true, hasGlitch = true, hasRed = true) {
    const container = document.getElementById('game-container');
    
    // Play sound
    playScareSound();

    if (hasRed) {
        container.classList.add('flash-red');
        setTimeout(() => container.classList.remove('flash-red'), 600);
    }

    if (hasShake) {
        container.classList.add('shake-active');
        setTimeout(() => container.classList.remove('shake-active'), 400);
    }

    if (hasGlitch) {
        document.body.classList.add('glitch-active');
        setTimeout(() => document.body.classList.remove('glitch-active'), 300);
    }
}


// --- GAME ENGINE FLOW ---

// Start game transition
document.getElementById('btn-start').addEventListener('click', () => {
    initAudio();
    if (audioCtx && audioCtx.state === 'suspended') {
        audioCtx.resume();
    }
    switchScreen('screen-start', 'screen-game');
    initGame();
});

document.getElementById('btn-restart').addEventListener('click', () => {
    switchScreen('screen-ending', 'screen-start');
});

function switchScreen(fromId, toId) {
    const fromScreen = document.getElementById(fromId);
    const toScreen = document.getElementById(toId);
    
    fromScreen.classList.remove('active');
    setTimeout(() => {
        toScreen.classList.add('active');
    }, 150);
}

function initGame() {
    state = {
        sanity: 100,
        battery: 100,
        distance: 800,
        flashlightOn: true,
        hasSalt: false,
        escaped: false,
        loopCount: 0,
        audioInitialized: true
    };
    
    updateFlashlightUI();
    updateHUD();
    showEvent('prologue');
}

function updateHUD() {
    document.getElementById('val-distance').innerText = `${state.distance}m`;
    
    // Update Sanity
    document.getElementById('val-sanity').innerText = `${state.sanity}/100`;
    document.getElementById('bar-sanity').style.width = `${state.sanity}%`;

    // Update Battery
    document.getElementById('val-battery').innerText = `${state.battery}%`;
    const barBattery = document.getElementById('bar-battery');
    barBattery.style.width = `${state.battery}%`;
    
    if (state.battery <= 0) {
        state.flashlightOn = false;
        updateFlashlightUI();
    }
    
    updateDroneVolume();
}

function showEvent(eventId) {
    const event = EVENTS[eventId];
    if (!event) return;

    // Apply locations or badges
    const badge = document.getElementById('loc-badge');
    badge.innerText = event.locationName || "暗い夜道";
    
    document.getElementById('event-title').innerText = event.title;
    
    let descriptionText = typeof event.text === 'function' ? event.text() : event.text;
    document.getElementById('event-text').innerHTML = descriptionText;

    // Render choice buttons
    const choiceContainer = document.getElementById('choices-container');
    choiceContainer.innerHTML = '';

    event.choices.forEach(choice => {
        if (choice.condition && !choice.condition()) {
            return;
        }

        const btn = document.createElement('button');
        btn.className = 'btn btn-choice';
        btn.innerHTML = choice.text;
        
        btn.addEventListener('click', () => {
            // Deplete battery on choice action if flashlight is ON
            if (state.flashlightOn) {
                state.battery = Math.max(0, state.battery - 12);
            }

            // Apply choice effects
            if (choice.effect) {
                choice.effect();
            }

            // Damage sanity if walking in absolute darkness
            if (!state.flashlightOn && choice.next !== 'ending_calc' && choice.next !== 'death_event') {
                state.sanity = Math.max(0, state.sanity - 20);
                triggerScareEffects(true, false, true); // Minor alert flash
            }
            
            // Constrain stats
            state.sanity = Math.max(0, Math.min(100, state.sanity));
            updateHUD();

            // Trigger SAN collapse ending
            if (state.sanity <= 0 && choice.next !== 'ending_calc') {
                showEvent('death_insanity');
                return;
            }

            // Next scene
            if (choice.next === 'ending_calc') {
                triggerEnding();
            } else {
                showEvent(choice.next);
            }
        });
        choiceContainer.appendChild(btn);
    });
}

function triggerEnding() {
    switchScreen('screen-game', 'screen-ending');
    
    let endingTitle = "帰還";
    let endingSubtitle = "Normal Escape";
    let endingIllust = "🏠";
    let endingText = "";
    let rank = "C";

    if (state.sanity <= 0) {
        endingTitle = "精神崩壊";
        endingSubtitle = "Madness Ending";
        endingIllust = "💀";
        endingText = `あなたは暗闇の恐怖と、視界の隅に這い寄る影たちに完全に耐えきれなくなりました。
        何が現実で、何が怪異なのかの区別がつかなくなり、気がつくと深夜の路上で虚空に向かって叫び続けていました。
        やがて深い闇があなたの意識を完全に飲み込んでいきました……。`;
        rank = "E (リタイア)";
    } else if (state.escaped) {
        if (state.sanity >= 80) {
            endingTitle = "完全帰還：いつもの日常へ";
            endingSubtitle = "True Happy Ending";
            endingIllust = "🌟";
            endingText = `アパートのエントランスに入り、自宅の鍵を差し込みドアを開けると、見慣れたリビングの光があなたを迎えてくれました。
            振り返ってもそこにはいつもの夜道があるだけです。
            「あぁ、やっと帰れた……」
            温かいお風呂に入り、冷えた体を温めながら、あの怪異がただの幻覚だったのだと自分に言い聞かせ、深い眠りにつきました。`;
            rank = "S (生存者プロ)";
        } else {
            endingTitle = "生存：消えない違和感";
            endingSubtitle = "Normal Ending";
            endingIllust = "🚪";
            endingText = `どうにか走り抜け、アパートの自室に滑り込みました。
            鍵をかけ、チェーンをはめて床にへたり込みます。
            生存することはできましたが、あなたの心には消えないトラウマが刻まれました。
            今でも窓の外で「コツ…コツ…」と、あなたの帰宅を待つような足音が聞こえる気がして、夜中に何度も目が覚めてしまいます。`;
            rank = "B (一般生存者)";
        }
    } else {
        // Trapped in Loop Ending
        endingTitle = "終焉：果てなき夜の彷徨";
        endingSubtitle = "Loop Ending";
        endingIllust = "🌀";
        endingText = `走っても走っても、見慣れたアパートの前に戻ってきてしまいます。
        時計の針は深夜11時30分から1分も動いていません。
        懐中電灯のバッテリーも尽き、あなたは永遠に明けることのない深夜のループ街路に閉じ込められてしまいました。
        背後の闇から、ついに何かが手を伸ばしてきました……。`;
        rank = "D (迷い人)";
    }

    document.getElementById('ending-title').innerText = endingTitle;
    document.getElementById('ending-subtitle').innerText = endingSubtitle;
    document.getElementById('ending-text').innerText = endingText;
    document.getElementById('ending-illust').innerText = endingIllust;
    
    document.getElementById('score-sanity').innerText = `${state.sanity}%`;
    document.getElementById('score-distance').innerText = `${state.distance}m`;
    document.getElementById('score-battery').innerText = `${state.battery}%`;
    document.getElementById('score-rank').innerText = rank;

    // Shut down audio drone
    if (humGain && audioCtx) {
        humGain.gain.setValueAtTime(0, audioCtx.currentTime);
    }
    if (heartbeatInterval) clearInterval(heartbeatInterval);
}

// --- HORROR SCENARIO EVENTS DATABASE ---

const EVENTS = {
    prologue: {
        title: "ループする街角",
        locationName: "深夜11:30",
        text: "残業が終わり、深夜の住宅街を歩いています。\nしかし、おかしなことに気づきました。\nさっき通り過ぎたはずの『古びた消火器の赤い看板』が、また前方に現れたのです。\n辺りは恐ろしいほど静まり返っています。",
        choices: [
            {
                text: "🔦 懐中電灯を点けて、慎重に進む (バッテリーを消費するが安全)",
                next: "loop_start",
                effect: () => {
                    state.flashlightOn = true;
                    updateFlashlightUI();
                    state.distance -= 100;
                }
            },
            {
                text: "🕶️ 電池を節約するため、懐中電灯を消して進む (恐怖が増す)",
                next: "loop_start",
                effect: () => {
                    state.flashlightOn = false;
                    updateFlashlightUI();
                    state.sanity -= 15;
                    state.distance -= 100;
                    triggerScareEffects(true, false, true);
                }
            }
        ]
    },

    loop_start: {
        title: "背後の足音",
        locationName: "街角 (残り700m)",
        text: () => {
            let desc = "看板を通り過ぎると、背後の暗闇から<strong>「コツ……コツ……」</strong>と足音が聞こえてきました。<br>";
            desc += "あなたが足を止めると、足音も止まります。<br>";
            if (!state.flashlightOn) {
                desc += "<br><span style='color:var(--blood-red);'>※周囲は真っ暗です。正気度が低下しやすくなっています。</span>";
            }
            return desc;
        },
        choices: [
            {
                text: "🔦 懐中電灯で後ろの暗闇を照らす (バッテリー消費、足音の正体を確認)",
                next: "footstep_reveal",
                condition: () => state.flashlightOn,
                effect: () => {
                    state.sanity -= 10;
                    triggerScareEffects(true, true, false);
                }
            },
            {
                text: "🏃 振り返らずに走って逃げる (距離-100m、体力を使い足音を振り切る)",
                next: "street_split",
                effect: () => {
                    state.distance -= 100;
                    state.sanity -= 15;
                }
            },
            {
                text: "💡 懐中電灯を今すぐ点ける",
                next: "loop_start",
                condition: () => !state.flashlightOn && state.battery > 0,
                effect: () => {
                    state.flashlightOn = true;
                    updateFlashlightUI();
                }
            }
        ]
    },

    footstep_reveal: {
        title: "光の中に浮き出るもの",
        locationName: "暗闇の境界 (残り700m)",
        text: "ライトを向けると、そこには誰もいませんでした。\nただ、アスファルトの上に「濡れた足跡」だけが点々と残り、あなたの目の前でピタッと静止しています。\nぞっとする寒気が走り、呼吸が荒くなります。",
        choices: [
            {
                text: "🏃 叫び出しそうなのを堪えて、一気に走り去る",
                next: "street_split",
                effect: () => {
                    state.distance -= 100;
                }
            }
        ]
    },

    street_split: {
        title: "歪んだ分かれ道",
        locationName: "分岐点 (残り600m)",
        text: "走り続けると、T字路に出ました。\n左の道は街灯が壊れて完全に暗黒ですが、自宅へのショートカットです。\n右の道は遠回りですが、少しだけ街灯が灯っています。\n背後からの気配が次第に近づいています……！",
        choices: [
            {
                text: "🕳️ 左の暗黒の道へ進む (距離-200m、危険)",
                next: "dark_alley",
                effect: () => {
                    state.distance -= 200;
                    state.sanity -= 10;
                }
            },
            {
                text: "💡 右の街灯がある道へ進む (距離-50m、比較的安全)",
                next: "phone_booth_event",
                effect: () => {
                    state.distance -= 50;
                }
            }
        ]
    },

    dark_alley: {
        title: "暗黒の路地と「それ」",
        locationName: "狭い路地 (残り400m)",
        text: () => {
            let desc = "壁が迫る狭い路地。上空の雲が厚く、月明かりすら届きません。<br>";
            if (state.flashlightOn) {
                desc += "懐中電灯で前方を照らした瞬間、**電柱の陰から異常に長い手が這い出てくる**のが見えました！<br>その手は急速にあなたに向かって伸びてきます！";
            } else {
                desc += "真っ暗闇の中、すぐ隣の壁を**「シャリ…シャリ…」と何かが爪で引っ掻きながら並走している音**が聞こえます！パニックになりそうです！";
            }
            return desc;
        },
        choices: [
            {
                text: "🔦 ライトをその影に直接浴びせ、ひるませる！",
                next: "phone_booth_event",
                condition: () => state.flashlightOn,
                effect: () => {
                    state.sanity -= 20;
                    state.battery -= 10;
                    triggerScareEffects(true, true, true);
                    alert("怪異は光を嫌い、闇の奥へ引っ込みました！");
                }
            },
            {
                text: "🏃 暗闇の中をがむしゃらに突っ切る！ (大ダメージ)",
                next: "death_captured",
                condition: () => !state.flashlightOn,
                effect: () => {}
            },
            {
                text: "💡 懐中電灯のスイッチを大慌てで入れる！",
                next: "dark_alley",
                condition: () => !state.flashlightOn && state.battery > 0,
                effect: () => {
                    state.flashlightOn = true;
                    updateFlashlightUI();
                }
            }
        ]
    },

    phone_booth_event: {
        title: "鳴り響く公衆電話",
        locationName: "路上 (残り350m)",
        text: "路地を抜けると、道端に壊れかけの古い公衆電話ボックスがありました。\nあなたが通りかかった瞬間、中に誰もいないはずの電話が、けたたましく鳴り出しました。\n液晶画面には「444-4444」の数字が明滅しています。",
        choices: [
            {
                text: "📞 受話器を恐る恐る取る",
                next: "phone_answer",
                effect: () => {
                    state.sanity -= 25;
                    triggerScareEffects(true, true, true);
                }
            },
            {
                text: "🏃 無視して全力で走り去る (距離-100m)",
                next: "conveni_ruins",
                effect: () => {
                    state.distance -= 100;
                }
            }
        ]
    },

    phone_answer: {
        title: "受話器からの囁き",
        locationName: "電話ボックス内 (残り350m)",
        text: "受話器を耳に当てると、ひどいノイズの向こうから、少女のような掠れた声が聞こえました。\n\n『う　し　ろ　に　い　る　よ』\n\n冷たい息があなたの首筋にかかった気がしました！",
        choices: [
            {
                text: "😱 受話器を投げ捨ててボックスから飛び出す！",
                next: "conveni_ruins",
                effect: () => {
                    state.distance -= 50;
                }
            }
        ]
    },

    conveni_ruins: {
        title: "虚無のコンビニ",
        locationName: "コンビニ前 (残り250m)",
        text: "遠くに明るいコンビニの看板が見え、あなたは安堵して走り寄りました。\nしかし近くまで行くと、看板のライトは異様に暗く、店内は商品棚がすべて空っぽで廃墟のようになっていました。\nガラス扉には内側から無数の「黒い手形」が押し付けられています。",
        choices: [
            {
                text: "🔍 入口付近の地面に、盛り塩と『清めの塩パック』が落ちているのを見つける (拾う)",
                next: "apartment_approach",
                effect: () => {
                    state.hasSalt = true;
                    state.distance -= 100;
                    alert("「清めの塩」を手に入れた！");
                }
            },
            {
                text: "🏃 不気味なので一刻も早く立ち去る (距離-100m)",
                next: "apartment_approach",
                effect: () => {
                    state.distance -= 100;
                }
            }
        ]
    },

    apartment_approach: {
        title: "アパートの入り口",
        locationName: "アパート前 (残り150m)",
        text: "ようやく自宅アパートの建物が見えてきました！\nしかし、エントランスの自動ドアの前に、誰かが立っています。\n赤い傘を差した女です。今は雨など降っていないのに……。\n彼女はこちらをじっと見つめており、その顔には目も鼻もなく、大きな口だけが裂けています。",
        choices: [
            {
                text: "🧂 拾った「清めの塩」を女に向けて思い切り投げつける！",
                next: "apartment_entrance_clear",
                condition: () => state.hasSalt,
                effect: () => {
                    state.hasSalt = false;
                    alert("塩を投げつけると、女は耳をつんざく悲鳴を上げて黒い霧のように消え去りました！");
                }
            },
            {
                text: "🔦 懐中電灯の光を女の顔に浴びせる！",
                next: "apartment_scare_face",
                condition: () => state.flashlightOn,
                effect: () => {
                    state.sanity -= 35;
                    triggerScareEffects(true, true, true);
                }
            },
            {
                text: "😨 恐怖で動けず、引き返そうとする (元のループへ逆戻り)",
                next: "loop_start",
                effect: () => {
                    state.distance = 700; // Reset back
                    state.loopCount += 1;
                    triggerScareEffects(true, false, true);
                    alert("引き返した瞬間、周囲の景色がぐにゃりと歪み、また最初の消火器の看板の前に戻ってしまいました！");
                }
            }
        ]
    },

    apartment_scare_face: {
        title: "裂けた口",
        locationName: "エントランス前 (残り150m)",
        text: "光を浴びた女はガタガタと異常な速度で震え出し、**「見タナァアア！」**と叫んであなたに襲いかかってきました！\n顔の裂けた口が大きく広がり、目の前が真っ赤に染まります！",
        choices: [
            {
                text: "🏃 必死で体当たりして自動ドアの中に滑り込む！",
                next: "apartment_inside",
                effect: () => {
                    state.distance = 0;
                    state.escaped = true;
                }
            }
        ]
    },

    apartment_entrance_clear: {
        title: "消えた女",
        locationName: "エントランス内 (残り50m)",
        text: "女が消え、自動ドアが静かに開きました。\nエントランスに入ると、ようやく冷たい空気から解放されます。\nエレベーターに乗って自室を目指しましょう。",
        choices: [
            {
                text: "🚪 自分の部屋の鍵を開けて入る",
                next: "ending_calc",
                effect: () => {
                    state.distance = 0;
                    state.escaped = true;
                }
            }
        ]
    },

    apartment_inside: {
        title: "最後の疾走",
        locationName: "共用廊下 (残り0m)",
        text: "後ろから恐ろしい勢いでドアを叩く音が聞こえます！\nあなたは自分の部屋の前にたどり着き、震える手で鍵を開け、中に飛び込みました！",
        choices: [
            {
                text: "🚪 ドアを閉めて鍵とチェーンをかける",
                next: "ending_calc",
                effect: () => {
                    state.distance = 0;
                    state.escaped = true;
                }
            }
        ]
    },

    // --- DEATH / GAME OVER EVENTS ---
    death_insanity: {
        title: "理性の崩壊",
        locationName: "暗闇の底",
        text: "心臓の鼓動が耳を突き破らんばかりに鳴り響いています。\n目の前の暗闇がのたうち回り、無数の囁き声があなたの脳内を埋め尽くしました。\nもう考えることはできません……。あなたは正気を失いました。",
        choices: [
            {
                text: "💀 闇に呑まれる……",
                next: "ending_calc",
                effect: () => {
                    state.sanity = 0;
                }
            }
        ]
    },

    death_captured: {
        title: "捕獲",
        locationName: "暗闇の底",
        text: "真っ暗闇の中、冷たい無数の手があなたの足首を掴みました。\n引っ張られてコンクリートの上に倒れたあなたの視界に、ゆっくりと「何か」が這い寄ってきます。\n叫び声は闇にかき消され、あなたはどこかへ引きずり去られました……。",
        choices: [
            {
                text: "💀 意識が途切れる……",
                next: "ending_calc",
                effect: () => {
                    state.sanity = 0;
                }
            }
        ]
    }
};
