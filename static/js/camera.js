/**
 * camera.js - Webcam capture, base64 frame sending, and attendance result display
 * Used on the Live Attendance page (/attendance/live/<session_id>)
 */

let stream = null;
let recognitionInterval = null;
let SESSION_ID = null;

function initLiveAttendance(sessionId) {
    SESSION_ID = sessionId;
    // Poll attendance list every 3 seconds for the side panel
    setInterval(() => pollAttendance(sessionId), 3000);
    pollAttendance(sessionId);
}

let recognitionTimeout = null;
let isRecognizing = false;

async function startCamera() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { width:640, height:480 } });
        const video = document.getElementById('videoEl');
        video.srcObject = stream;
        await video.play();

        document.getElementById('startBtn').style.display = 'none';
        document.getElementById('stopBtn').style.display = '';

        // Start processing loop
        isRecognizing = false;
        recognitionLoop();
    } catch (err) {
        alert('Could not access camera: ' + err.message);
    }
}

function stopCamera() {
    if (stream) {
        stream.getTracks().forEach(t => t.stop());
        stream = null;
    }
    if (recognitionTimeout) {
        clearTimeout(recognitionTimeout);
        recognitionTimeout = null;
    }
    document.getElementById('startBtn').style.display = '';
    document.getElementById('stopBtn').style.display = 'none';
    document.getElementById('faceOverlayMsg').textContent = '';
}

async function recognitionLoop() {
    if (!stream) return;
    if (!isRecognizing) {
        isRecognizing = true;
        await captureAndSendFrame();
        isRecognizing = false;
    }
    recognitionTimeout = setTimeout(recognitionLoop, 300);
}

async function captureAndSendFrame() {
    const video = document.getElementById('videoEl');
    const canvas = document.getElementById('canvasEl');
    if (!video || !canvas || !stream) return;

    // Use an offscreen canvas to capture the frame without freezing the visible video
    const offscreen = document.createElement('canvas');
    offscreen.width = video.videoWidth;
    offscreen.height = video.videoHeight;
    const offCtx = offscreen.getContext('2d');
    
    // Mirror the frame sent to the server to match the CSS scaleX(-1) mirror AND capture.html's training data mirror
    offCtx.translate(offscreen.width, 0);
    offCtx.scale(-1, 1);
    offCtx.drawImage(video, 0, 0);
    const frame_b64 = offscreen.toDataURL('image/jpeg', 0.7);

    try {
        const resp = await fetch('/api/frame', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ frame_b64, session_id: SESSION_ID })
        });

        if (!resp.ok) return;
        const results = await resp.json();
        
        // Prepare visible canvas for bounding boxes
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext('2d');
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        
        handleRecognitionResults(ctx, results);
    } catch (e) {
        // silent fail - don't spam alerts on network issues
    }
}

function handleRecognitionResults(ctx, results) {
    if (!Array.isArray(results)) return;

    const msgEl = document.getElementById('faceOverlayMsg');
    const messages = [];

    results.forEach(r => {
        const [top, right, bottom, left] = r.box || [0,0,0,0];
        const bw = right - left;
        const bh = bottom - top;

        // Draw bounding box
        if (r.unknown) {
            ctx.strokeStyle = '#ef4444';
        } else if (r.is_live) {
            ctx.strokeStyle = '#22c55e';
        } else {
            ctx.strokeStyle = '#f59e0b';
        }
        ctx.lineWidth = 2;
        ctx.strokeRect(left, top, bw, bh);

        // Label
        ctx.fillStyle = ctx.strokeStyle;
        ctx.font = '13px Inter, sans-serif';
        if (r.unknown) {
            ctx.fillText('Unknown', left, top - 6);
            messages.push('⚠ Unknown face detected');
        } else {
            ctx.fillText(`ID:${r.student_id} ${r.confidence.toFixed(1)}%`, left, top - 14);
            ctx.fillText(r.is_live ? '✓ LIVE' : `Blinks: ${r.blink_count}`, left, top - 2);
            if (r.attendance_result) {
                if (r.attendance_result.success) {
                    messages.push(`✅ ${r.attendance_result.student_name} marked`);
                    refreshAttendance();
                } else if (r.attendance_result.duplicate) {
                    messages.push(`✓ Already marked`);
                } else if (r.attendance_result.message) {
                    messages.push(`❌ Error: ${r.attendance_result.message}`);
                }
            }
        }
    });

    if (messages.length) msgEl.textContent = messages.join(' | ');
}

async function pollAttendance(sessionId) {
    try {
        const [attResp, statsResp] = await Promise.all([
            fetch(`/api/session/${sessionId}/attendance`),
            fetch(`/api/session/${sessionId}/stats`)
        ]);

        const attendance = await attResp.json();
        const stats      = await statsResp.json();

        // Update counts
        const presentEl = document.getElementById('presentCount');
        const absentEl  = document.getElementById('absentCount');
        if (presentEl) presentEl.textContent = stats.present ?? 0;
        if (absentEl)  absentEl.textContent  = stats.absent ?? 0;

        // Update list
        renderAttendanceList(attendance);
    } catch (e) { /* ignore */ }
}

function refreshAttendance() {
    if (SESSION_ID) pollAttendance(SESSION_ID);
}

function renderAttendanceList(records) {
    const listEl = document.getElementById('attendanceList');
    if (!listEl) return;

    if (!records.length) {
        listEl.innerHTML = `<div style="padding:1rem;color:var(--text-muted)">No attendance yet for this session...</div>`;
        return;
    }

    listEl.innerHTML = records.map(r => `
        <div class="att-item">
            <div class="att-avatar">${(r.student_name || '?')[0].toUpperCase()}</div>
            <div style="flex:1;min-width:0">
                <div style="font-weight:600;font-size:0.9rem">${escapeHtml(r.student_name)}</div>
                <small style="color:var(--text-muted)">${escapeHtml(r.roll_no)} &nbsp; ${r.time}</small>
                ${r.confidence_score > 0 ? `
                <div class="confidence-bar">
                    <div class="confidence-fill" style="width:${r.confidence_score}%"></div>
                </div>` : ''}
            </div>
            <span class="badge badge-${r.status === 'Present' ? 'success' : r.status === 'QR' ? 'info' : 'danger'}">
                ${r.status}
            </span>
        </div>
    `).join('');
}

function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
