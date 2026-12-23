(() => {
  const $ = (id) => document.getElementById(id);
  const uploadForm = $("uploadForm");
  const videoInput = $("videoInput");
  const dropzone = $("dropzone");
  const fileName = $("fileName");
  const lineY = $("lineY");
  const conf = $("conf");
  const lineYValue = $("lineYValue");
  const confValue = $("confValue");
  const status = $("uploadStatus");
  const analyzeBtn = $("analyzeBtn");
  const toast = $("toast");
  let selectedFile = null;
  let loadingTimer = null;
  let toastTimer = null;

  const classZh = { car: "小汽车", truck: "卡车", bus: "公交车", motorcycle: "摩托车" };
  const dirZh = { toward: "驶近", away: "驶离" };

  function showToast(message, isError = false) {
    toast.textContent = message;
    toast.classList.toggle("error", isError);
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 4200);
  }

  function setStatus(message, kind = "") {
    status.textContent = message;
    status.className = "upload-status" + (kind ? " " + kind : "");
  }

  function pad2(n) {
    return String(Math.max(0, Number(n) || 0)).padStart(2, "0");
  }

  function checkFile(file) {
    if (!file) return false;
    const okExt = /\.(mp4|mov|avi|mkv|webm|m4v)$/i.test(file.name);
    if (!okExt) {
      showToast("请选择 mp4 / mov / avi / mkv / webm 视频。", true);
      return false;
    }
    if (file.size > 120 * 1024 * 1024) {
      showToast("视频超过 120 MB，请压缩或裁剪后重试。", true);
      return false;
    }
    return true;
  }

  function chooseFile(file) {
    if (!checkFile(file)) return;
    selectedFile = file;
    fileName.textContent = `${file.name} · ${(file.size / 1024 / 1024).toFixed(1)} MB`;
    setStatus("文件已就绪，点击“开始分析”。");
  }

  function renderEvents(events) {
    const tbody = $("eventRows");
    if (!events || events.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty-cell">本次分析没有检测到越线车辆。</td></tr>';
      return;
    }
    tbody.innerHTML = events.slice(0, 12).map((e, i) => {
      const c = e.class_name || "car";
      const d = e.direction || "toward";
      const speed = e.speed_kmh == null ? "—" : `${Math.round(e.speed_kmh)} km/h`;
      return `<tr>
        <td>${pad2(i + 1)}</td>
        <td>${Number(e.timestamp || 0).toFixed(2)} s</td>
        <td>#${e.track_id}</td>
        <td><span class="chip class-${c}">${classZh[c] || c}</span></td>
        <td><span class="dir dir-${d}">${dirZh[d] || d}</span></td>
        <td>${speed}</td>
      </tr>`;
    }).join("");
  }

  function updateUI(s) {
    const total = Number(s.total || 0);
    const toward = Number((s.by_direction || {}).toward || 0);
    const away = Number((s.by_direction || {}).away || 0);
    const files = s.files || {};

    $("heroTotal").textContent = pad2(total);
    $("heroToward").textContent = pad2(toward);
    $("heroAway").textContent = pad2(away);
    $("metricTotal").textContent = total;
    $("metricToward").textContent = toward;
    $("metricAway").textContent = away;
    $("metricSpeed").innerHTML = s.avg_speed_kmh == null
      ? "—"
      : `${Math.round(Number(s.avg_speed_kmh))}<em>km/h</em>`;
    $("metricFps").innerHTML = `${Number(s.processing_fps || 0).toFixed(1)}<em>FPS</em>`;

    $("runModel").textContent = s.model_name || "yolo11n.pt";
    $("runTracker").textContent = s.tracker || "bytetrack.yaml";
    $("runDuration").textContent = `${Number(s.duration_sec || 0).toFixed(1)} s`;
    $("runFrames").textContent = s.processed_frames || 0;
    $("runImgsz").textContent = `${s.imgsz || 960} px`;
    $("runConf").textContent = Number(s.conf == null ? 0.25 : s.conf).toFixed(2);
    $("runDevice").textContent = s.device || "CPU";
    $("runTime").textContent = `${Number(s.processing_sec || 0).toFixed(1)} s`;
    $("eventCount").textContent = `${total} events`;
    renderEvents(s.events || []);

    const v = $("resultVideo");
    if (v && files["counted.mp4"]) {
      v.pause();
      v.poster = files["poster.jpg"] || "";
      const source = $("videoSource");
      source.src = files["counted.mp4"];
      v.load();
    }
    $("videoTitle").textContent = `${s.source_name || "上传视频"} · ${s.source_width || 0}×${s.source_height || 0} · ${Number(s.source_fps || 0).toFixed(0)} FPS`;

    if (files["summary_chart.png"]) $("summaryChart").src = `${files["summary_chart.png"]}?t=${Date.now()}`;
    if (files["counted.mp4"]) $("downloadVideo").href = files["counted.mp4"];
    if (files["events.csv"]) $("downloadCsv").href = files["events.csv"];
    if (files["result.json"]) $("downloadJson").href = files["result.json"];
  }

  function startLoading() {
    const steps = [
      "正在解码视频并校验分辨率…",
      "YOLO 正在逐帧检测，ByteTrack 维持轨迹 ID…",
      "轨迹与计数线求交，执行轨迹级去重…",
      "正在编码 H.264 视频并生成 CSV / 报告…",
    ];
    let i = 0;
    setStatus(steps[0], "loading");
    clearInterval(loadingTimer);
    loadingTimer = setInterval(() => {
      i = (i + 1) % steps.length;
      setStatus(steps[i], "loading");
    }, 5500);
  }

  lineY.addEventListener("input", () => { lineYValue.textContent = lineY.value; });
  conf.addEventListener("input", () => { confValue.textContent = Number(conf.value).toFixed(2); });

  videoInput.addEventListener("change", () => {
    if (videoInput.files && videoInput.files[0]) chooseFile(videoInput.files[0]);
  });

  ["dragenter", "dragover"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
    });
  });
  dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) chooseFile(file);
  });

  uploadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      showToast("请先选择一个道路视频文件。", true);
      dropzone.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    const fd = new FormData();
    fd.append("video", selectedFile, selectedFile.name);
    fd.append("line_y", lineY.value);
    fd.append("conf", conf.value);

    analyzeBtn.disabled = true;
    analyzeBtn.innerHTML = "CPU 正在分析，请稍候…";
    startLoading();
    try {
      const resp = await fetch("/api/analyze", { method: "POST", body: fd });
      let data;
      try { data = await resp.json(); } catch (_) { throw new Error(`服务返回异常（HTTP ${resp.status}）`); }
      if (!resp.ok || !data.ok) throw new Error(data.error || "分析失败，请重试。");
      clearInterval(loadingTimer);
      updateUI(data.summary);
      setStatus(`分析完成：共 ${data.summary.total} 辆次，结果已更新到页面。`, "success");
      showToast("分析完成，视频与报表已更新。");
      $("demo").scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      clearInterval(loadingTimer);
      setStatus(err.message || "分析失败，请重试。", "error");
      showToast(err.message || "分析失败，请重试。", true);
    } finally {
      analyzeBtn.disabled = false;
      analyzeBtn.innerHTML = "重新分析 <span>→</span>";
    }
  });
})();