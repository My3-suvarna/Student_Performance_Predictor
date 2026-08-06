// =====================================================================
// EDUPULSE - MAIN APPLICATION CONTROLLER
// =====================================================================
const API_BASE_URL = "http://127.0.0.1:5000/api";

// --- APPLICATION STATE ---
let currentSessionUser    = null;
let currentSubjectId      = null;
let completeClassRoster   = [];
let selectedStudentProfile = null;
let trajectoryChartInstance = null;
let distributionChartInstance = null;
let donutChartInstance    = null;
let simDebounceTimer      = null;
let auditRosterCache      = [];
let globalDonutChartInstance = null;

// =====================================================================
// STAGE CONTAINERS
// =====================================================================
const loginContainer     = document.getElementById("login-container");
const setupContainer     = document.getElementById("setup-container");
const dashboardContainer = document.getElementById("dashboard-container");
const loginForm          = document.getElementById("login-form");
const wizardSemester     = document.getElementById("wizard-semester");
const wizardSubject      = document.getElementById("wizard-subject");
const launchEngineBtn    = document.getElementById("launch-engine-btn");
const heatmapGrid        = document.getElementById("heatmap-grid");

// =====================================================================
// MAIN TAB SWITCHER ENGINE
// =====================================================================
window.switchTab = function(tabName, element) {
    document.querySelectorAll(".tab-content").forEach(tab => {
        tab.classList.add("hide");
        tab.classList.remove("active");
    });
    const targetTab = document.getElementById(`tab-${tabName}`);
    if (targetTab) {
        targetTab.classList.remove("hide");
        targetTab.classList.add("active");
    }
    document.querySelectorAll(".nav-link").forEach(link => link.classList.remove("active"));
    if (element) {
        element.classList.add("active");
    } else {
        const matchingLink = document.getElementById(`nav-${tabName}`);
        if (matchingLink) matchingLink.classList.add("active");
    }
    
    const headerActions = document.querySelector('.header-actions');
    const metricsGrid = document.querySelector('.metrics-grid');
    
    if (tabName === 'admin') {
        if (headerActions) headerActions.style.display = 'none';
        if (metricsGrid) metricsGrid.style.display = 'none';
        loadAdminConsoleEngine();
    } else {
        if (headerActions) headerActions.style.display = 'flex';
        if (metricsGrid) metricsGrid.style.display = 'grid';
    }
};

// ── ADMIN SUB-TAB SWITCHER ──
window.switchAdminSubTab = function(subTabName, element) {
    document.querySelectorAll(".admin-subtab-content").forEach(t => {
        t.classList.add("hide");
        t.classList.remove("active");
    });
    const target = document.getElementById(`admin-sub-${subTabName}`);
    if (target) {
        target.classList.remove("hide");
        target.classList.add("active");
    }
    document.querySelectorAll(".admin-subtab-btn").forEach(btn => btn.classList.remove("active"));
    if (element) element.classList.add("active");

    if (subTabName === 'mapper')  loadAssignmentsList();
    if (subTabName === 'mlaudit') initAuditPanel();
};

// ── LOGOUT LOGIC ──
const sidebarLogoutBtn = document.getElementById("sidebar-logout-btn");
const topLogoutBtn = document.getElementById("logout-btn");

const handleLogout = () => {
    // Reset state
    currentSessionUser = null;
    currentSubjectId = null;
    completeClassRoster = [];
    selectedStudentProfile = null;
    
    // Hide dashboard, show login
    dashboardContainer.classList.add("hide");
    setupContainer.classList.add("hide");
    loginContainer.classList.remove("hide");
    
    // Reset login form
    loginForm.reset();
};

if (sidebarLogoutBtn) sidebarLogoutBtn.addEventListener("click", handleLogout);
if (topLogoutBtn) topLogoutBtn.addEventListener("click", handleLogout);

// =====================================================================
// INTERACTION 1: LOGIN — ADMIN & TEACHER ROUTING (UNCHANGED LOGIC)
// =====================================================================
loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const email    = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;
    const errorBox = document.getElementById("login-error");
    errorBox.classList.add("hide");

    try {
        const res = await fetch(`${API_BASE_URL}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Authentication failed.");

        if (data.role !== "TEACHER" && data.role !== "ADMIN") {
            alert("Access limited to authorized roles only.");
            return;
        }

        currentSessionUser = data;

        // ── TEACHER FLOW (completely untouched) ──
        if (data.role === "TEACHER") {
            const userDisp = document.getElementById("session-username-display");
            if (userDisp) userDisp.innerText = data.name || "Faculty Member";
            loginContainer.classList.add("hide");
            setupContainer.classList.remove("hide");
            fetchTeacherSemesters(data.teacher_id);

        // ── ADMIN FLOW ──
        } else if (data.role === "ADMIN") {
            const userDisp = document.getElementById("session-username-display");
            if (userDisp) userDisp.innerText = data.name || "Head of the Department";
            loginContainer.classList.add("hide");
            setupContainer.classList.add("hide");
            dashboardContainer.classList.remove("hide");

            // Switch all tabs to hide, then reveal admin
            document.querySelectorAll(".tab-content").forEach(t => {
                t.classList.add("hide");
                t.classList.remove("active");
            });
            const adminTab = document.getElementById("tab-admin");
            if (adminTab) {
                adminTab.classList.remove("hide");
                adminTab.classList.add("active");
            }

            // Reveal admin nav link as active, and hide teacher-only links
            document.querySelectorAll(".nav-link").forEach(l => l.classList.remove("active"));
            
            const heatmapNav = document.getElementById("nav-heatmap");
            if (heatmapNav) heatmapNav.classList.add("hide");
            
            const analyticsNav = document.getElementById("nav-analytics");
            if (analyticsNav) analyticsNav.classList.add("hide");

            const adminNav = document.getElementById("nav-admin");
            if (adminNav) {
                adminNav.classList.remove("hide");
                adminNav.classList.add("active");
            }

            const titleEl    = document.getElementById("active-dashboard-title");
            const subtitleEl = document.getElementById("active-dashboard-subtitle");
            if (titleEl)    titleEl.innerText    = "Head of the Department Control Hub";
            if (subtitleEl) subtitleEl.innerText = "System-wide management & institutional oversight";

            // Show the admin badge
            const roleBadge = document.getElementById("desktop-role-badge");
            if (roleBadge) roleBadge.innerText = "Head of the Department";

            const headerActions = document.querySelector('.header-actions');
            const metricsGrid = document.querySelector('.metrics-grid');
            if (headerActions) headerActions.style.display = 'none';
            if (metricsGrid) metricsGrid.style.display = 'none';

            loadAdminConsoleEngine();
        }

    } catch (err) {
        errorBox.innerText = err.message;
        errorBox.classList.remove("hide");
    }
});


// =====================================================================
// INTERACTION 2: CASCADING DROPDOWNS (TEACHER FLOW — UNTOUCHED)
// =====================================================================
async function fetchTeacherSemesters(teacherId) {
    try {
        const res = await fetch(`${API_BASE_URL}/teacher/semesters/${teacherId}`);
        const semesters = await res.json();
        wizardSemester.innerHTML = '<option value="" disabled selected>-- Choose Semester Level --</option>';
        semesters.forEach(sem => {
            const opt = document.createElement("option");
            opt.value = sem;
            opt.text  = `Semester ${sem}`;
            wizardSemester.appendChild(opt);
        });
    } catch (err) {
        console.error("Failed to load semesters:", err);
    }
}

wizardSemester.addEventListener("change", async () => {
    const selectedSem = wizardSemester.value;
    const teacherId   = currentSessionUser.teacher_id;
    wizardSubject.innerHTML  = '<option value="" disabled selected>-- Choose Course Subject --</option>';
    wizardSubject.disabled   = true;
    launchEngineBtn.disabled = true;

    try {
        const res      = await fetch(`${API_BASE_URL}/teacher/subjects/${teacherId}/${selectedSem}`);
        const subjects = await res.json();
        if (res.ok && subjects.length > 0) {
            subjects.forEach(course => {
                const opt = document.createElement("option");
                opt.value = course.subject_id;
                opt.text  = course.subject_name;
                wizardSubject.appendChild(opt);
            });
            wizardSubject.disabled = false;
        }
    } catch (err) {
        console.error("Error fetching subjects:", err);
    }
});

wizardSubject.addEventListener("change", () => {
    launchEngineBtn.disabled = !wizardSubject.value;
});

// =====================================================================
// INTERACTION 3: LAUNCH DASHBOARD
// =====================================================================
launchEngineBtn.addEventListener("click", () => {
    const subjectId   = wizardSubject.value;
    const subjectName = wizardSubject.options[wizardSubject.selectedIndex].text;
    const semLabel    = wizardSemester.options[wizardSemester.selectedIndex].text;
    if (!subjectId) return;

    currentSubjectId = subjectId;
    setupContainer.classList.add("hide");
    dashboardContainer.classList.remove("hide");

    document.getElementById("active-dashboard-title").innerText   = `${subjectName} — Performance Matrix`;
    document.getElementById("active-dashboard-subtitle").innerText = `Active Track: ${semLabel}`;

    const tag = document.getElementById("sidebar-subject-tag");
    if (tag) tag.innerText = subjectName;

    switchTab('heatmap', document.getElementById('nav-heatmap'));
    loadClassRoster(subjectId);
});

// =====================================================================
// INTERACTION 4: HEATMAP MATRIX & METRICS
// =====================================================================
async function loadClassRoster(subjectId) {
    heatmapGrid.innerHTML = "<p style='padding:1rem;color:#94a3b8;'>Loading predictions...</p>";
    try {
        const res  = await fetch(`${API_BASE_URL}/predict/batch?subject_id=${subjectId}`);
        const data = await res.json();
        completeClassRoster = data.students || [];
        renderHeatmap(completeClassRoster);
        updateMetrics(completeClassRoster);
        loadClassAnalytics(subjectId);
        resetSimulator();
    } catch (err) {
        heatmapGrid.innerHTML = "<p style='padding:1rem;color:#ef4444;'>Error loading roster.</p>";
        console.error("Roster load error:", err);
    }
}

function renderHeatmap(roster) {
    heatmapGrid.innerHTML = "";
    if (!roster || roster.length === 0) {
        heatmapGrid.innerHTML = "<p style='padding:1rem;color:#6b7280;'>No matching students found.</p>";
        return;
    }
    roster.forEach(student => {
        const card = document.createElement("div");
        card.className = `student-cell-card ${student.tier}`;
        card.dataset.studentId = student.student_id;
        card.innerHTML = `
            <div style="font-size: 0.75rem; color: #64748b; margin-bottom: 4px;">${student.student_id}</div>
            <h4 title="${student.student_name}" style="margin: 0 0 8px 0; font-size: 1rem;">${student.student_name}</h4>
            <div class="student-stats" style="display: flex; justify-content: space-between; align-items: center;">
                <div style="display: flex; flex-direction: column;">
                    <small style="color: #64748b;">Attendance</small>
                    <strong>${student.attendance}%</strong>
                </div>
                <div style="display: flex; flex-direction: column; align-items: flex-end;">
                    <small style="color: #64748b;">Pred. Score</small>
                    <span class="score-badge" style="margin-top: 2px;">${student.predicted_score}%</span>
                </div>
            </div>
        `;
        card.addEventListener("click", () => {
            document.querySelectorAll(".student-cell-card").forEach(c => c.classList.remove("selected-active"));
            card.classList.add("selected-active");
            activateSimulator(student);
        });
        heatmapGrid.appendChild(card);
    });
}

function updateMetrics(roster) {
    document.getElementById("metric-total").innerText  = roster.length;
    document.getElementById("metric-green").innerText  = roster.filter(s => s.tier === "Green").length;
    document.getElementById("metric-yellow").innerText = roster.filter(s => s.tier === "Yellow").length;
    document.getElementById("metric-red").innerText    = roster.filter(s => s.tier === "Red").length;
}

// =====================================================================
// COHORT ANALYTICS VISUALIZATIONS
// =====================================================================
async function loadClassAnalytics(subjectId) {
    try {
        const res  = await fetch(`${API_BASE_URL}/class/analytics/${subjectId}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error);

        const insightsContainer = document.getElementById("insights-container");
        if (insightsContainer) {
            insightsContainer.innerHTML = "";
            if (data.insights && data.insights.length > 0) {
                data.insights.forEach(insight => {
                    const block = document.createElement("div");
                    block.className = "insight-item-node";
                    block.style.cssText = "padding:0.75rem;border-left:4px solid #4f46e5;background:#f8fafc;margin-bottom:0.5rem;border-radius:0 6px 6px 0;font-size:0.9rem;";
                    block.innerHTML = `<i class="fa-solid fa-circle-info" style="color:#4f46e5;margin-right:8px;"></i>${insight}`;
                    insightsContainer.appendChild(block);
                });
            } else {
                insightsContainer.innerHTML = "<p>Cohort data stable. No warnings detected.</p>";
            }
        }

        renderLeaderboardList("top-performers-list", data.top_performers, "fa-trophy", "#eab308");
        renderLeaderboardList("at-risk-list", data.at_risk, "fa-triangle-exclamation", "#ef4444");
        buildDistributionChart(data.distribution);
        buildDonutChart(data.green, data.yellow, data.red, data.avg_score);

    } catch (err) {
        console.error("Analytics processing exception:", err);
    }
}

function renderLeaderboardList(elementId, studentList, iconClass, iconColor) {
    const listContainer = document.getElementById(elementId);
    if (!listContainer) return;
    listContainer.innerHTML = "";
    if (!studentList || studentList.length === 0) {
        listContainer.innerHTML = "<p style='color:#94a3b8;font-size:0.9rem;'>No records found.</p>";
        return;
    }
    studentList.forEach(student => {
        const entry = document.createElement("div");
        entry.style.cssText = "display:flex;justify-content:space-between;align-items:center;padding:0.6rem 0;border-bottom:1px solid #f1f5f9;";
        entry.innerHTML = `
            <span style="font-size:0.9rem;font-weight:500;"><i class="fa-solid ${iconClass}" style="color:${iconColor};margin-right:8px;"></i>${student.student_name || student.student_id}</span>
            <strong style="color:#1e293b;font-size:0.95rem;">${student.score || student.predicted_score}%</strong>
        `;
        listContainer.appendChild(entry);
    });
}

function buildDistributionChart(distributionBuckets) {
    const ctx = document.getElementById("distributionChart");
    if (!ctx) return;
    if (distributionChartInstance) distributionChartInstance.destroy();
    distributionChartInstance = new Chart(ctx.getContext("2d"), {
        type: "bar",
        data: {
            labels: Object.keys(distributionBuckets),
            datasets: [{ label: "Student Count", data: Object.values(distributionBuckets), backgroundColor: "#6366f1", borderRadius: 4 }]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } }
        }
    });
}

function buildDonutChart(green, yellow, red, avgScore) {
    const ctx = document.getElementById("donutChart");
    if (!ctx) return;
    if (donutChartInstance) donutChartInstance.destroy();
    document.getElementById("donut-avg").innerText = `${avgScore}%`;
    donutChartInstance = new Chart(ctx.getContext("2d"), {
        type: "doughnut",
        data: {
            labels: ["Safe Zone", "Watch Zone", "Critical Zone"],
            datasets: [{ data: [green, yellow, red], backgroundColor: ["#10b981", "#f59e0b", "#ef4444"], borderWidth: 2 }]
        },
        options: {
            responsive: true, maintainAspectRatio: false, cutout: "75%",
            plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } }
        }
    });
}

// =====================================================================
// INTERACTION 5: SIMULATOR
// =====================================================================
function getSimEl(id) { return document.getElementById(id); }

async function activateSimulator(student) {
    selectedStudentProfile = student;
    const hint = document.getElementById("simulator-hint");
    if (hint) hint.classList.add("hide");
    const area = document.getElementById("simulator-interactive-area");
    if (area) area.classList.remove("simulator-disabled");

    getSimEl("sim-student-name").innerText = student.student_name;
    const scoreVal = student.predicted_score ?? student.baseline_predicted_score;
    getSimEl("sim-current-score").innerText = `${scoreVal}%`;

    const att   = Math.round(student.attendance);
    const study = Math.round(student.study_hours ?? student.weekly_study_hours);
    getSimEl("sim-attendance-slider").value = att;
    getSimEl("sim-attendance-val").innerText = `${att}%`;
    getSimEl("base-attendance-display").innerText = `Baseline: ${att}%`;
    getSimEl("sim-study-hours-slider").value = study;
    getSimEl("sim-study-val").innerText = `${study} hrs`;
    getSimEl("base-study-display").innerText = `Baseline: ${study} hrs/wk`;
    getSimEl("sim-baseline-display").innerText = `${scoreVal}%`;

    const defaultTarget = scoreVal < 40 ? 40 : scoreVal < 75 ? 75 : 85;
    getSimEl("sim-target-input").value = defaultTarget;
    getSimEl("target-score-display").innerText = `${defaultTarget}%`;

    getSimEl("sim-projected-score").innerText = "--";
    runSimulation();
}

document.addEventListener("input", (e) => {
    const id = e.target.id;
    if (id === "sim-target-input")         { getSimEl("target-score-display").innerText = `${e.target.value}%`; debounceSimulation(); }
    else if (id === "sim-attendance-slider") { getSimEl("sim-attendance-val").innerText = `${e.target.value}%`; debounceSimulation(); }
    else if (id === "sim-study-hours-slider"){ getSimEl("sim-study-val").innerText = `${e.target.value} hrs`; debounceSimulation(); }
});

function debounceSimulation() {
    clearTimeout(simDebounceTimer);
    simDebounceTimer = setTimeout(runSimulation, 300);
}

async function runSimulation() {
    if (!selectedStudentProfile || !currentSubjectId) return;
    const targetScore    = parseFloat(getSimEl("sim-target-input").value);
    const simulatedAtt   = parseFloat(getSimEl("sim-attendance-slider").value);
    const simulatedStudy = parseFloat(getSimEl("sim-study-hours-slider").value);
    const projectedEl    = getSimEl("sim-projected-score");
    projectedEl.innerText = "...";
    try {
        const res = await fetch(`${API_BASE_URL}/predict/simulate`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                student_id: selectedStudentProfile.student_id,
                subject_id: parseInt(currentSubjectId),
                attendance: simulatedAtt,
                weekly_study_hours: simulatedStudy,
                target_score: targetScore
            })
        });
        const result = await res.json();
        if (!res.ok) throw new Error(result.error);

        projectedEl.innerText = `${result.simulated_predicted_score}%`;
        projectedEl.style.color = result.simulated_predicted_score >= targetScore ? "#10b981" : "#ef4444";


        const baselineVal = selectedStudentProfile.predicted_score ?? selectedStudentProfile.baseline_predicted_score;
        drawTrajectoryChart(baselineVal, result.simulated_predicted_score, targetScore);
    } catch (err) {
        console.error("Simulation failed:", err);
        projectedEl.innerText = "Error";
    }
}

function drawTrajectoryChart(baseline, simulated, target) {
    const ctx = document.getElementById("trajectoryChart");
    if (!ctx) return;
    if (trajectoryChartInstance) trajectoryChartInstance.destroy();
    const lineColor = simulated >= target ? "#10b981" : "#4f46e5";
    trajectoryChartInstance = new Chart(ctx.getContext("2d"), {
        type: "line",
        data: {
            labels: ["Baseline", "Midway", "Projected"],
            datasets: [
                { label: "Target", data: [target, target, target], borderColor: "#9ca3af", borderDash: [5,5], pointRadius: 0, fill: false },
                { label: "Baseline", data: [baseline, baseline, baseline], borderColor: "#ef4444", borderDash: [3,3], pointRadius: 0, fill: false },
                { label: "Simulated Path", data: [baseline, (parseFloat(baseline)+parseFloat(simulated))/2, simulated], borderColor: lineColor, borderWidth: 3, fill: false }
            ]
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { min: 0, max: 100 } }
        }
    });
}

function resetSimulator() {
    selectedStudentProfile = null;
    const hint = document.getElementById("simulator-hint");
    if (hint) hint.classList.remove("hide");
    const area = document.getElementById("simulator-interactive-area");
    if (area) area.classList.add("simulator-disabled");
    if (trajectoryChartInstance) { trajectoryChartInstance.destroy(); trajectoryChartInstance = null; }
}

// =====================================================================
// NEW UI INTERACTIONS: PROGRESS, EDIT CIE, PROFILE
// =====================================================================


const editCieBtn = document.getElementById("edit-actuals-btn");
if (editCieBtn) {
    editCieBtn.addEventListener("click", () => {
        if (!selectedStudentProfile) return;
        const modal = document.getElementById("edit-metrics-modal");
        if (modal) {
            document.getElementById("edit-modal-student-name").innerText = selectedStudentProfile.student_name;
            document.getElementById("edit-modal-student-meta").innerText = `Student ID: ${selectedStudentProfile.student_id}`;
            document.getElementById("edit-attended").value = selectedStudentProfile.attended_classes || 0;
            document.getElementById("edit-total-classes").value = selectedStudentProfile.total_classes || 40;
            document.getElementById("edit-cie1").value = selectedStudentProfile.cie1_marks || 0;
            document.getElementById("edit-cie2").value = selectedStudentProfile.cie2_marks || "";

            modal.classList.remove("hide");
        }
    });
}

const viewProfileBtn = document.getElementById("view-profile-btn");
if (viewProfileBtn) {
    viewProfileBtn.addEventListener("click", () => {
        if (!selectedStudentProfile) return;
        const modal = document.getElementById("student-modal");
        if (modal) {
            document.getElementById("modal-student-name").innerText = selectedStudentProfile.student_name;
            document.getElementById("modal-student-meta").innerText = `${selectedStudentProfile.ug_specialization} • Semester ${selectedStudentProfile.semester} • ${selectedStudentProfile.subject_name}`;
            document.getElementById("modal-predicted-score").innerText = selectedStudentProfile.predicted_score.toFixed(1);
            
            document.getElementById("stat-attendance").innerText = `${selectedStudentProfile.attendance}%`;
            document.getElementById("stat-study").innerText = selectedStudentProfile.weekly_study_hours;
            document.getElementById("stat-lab").innerText = selectedStudentProfile.lab_internal_marks;
            document.getElementById("stat-theory").innerText = selectedStudentProfile.theory_internal_marks;
            document.getElementById("stat-sem1").innerText = selectedStudentProfile.sem1_gpa;
            document.getElementById("stat-sem2").innerText = selectedStudentProfile.sem2_gpa;
            
            // Platform engagement score was removed from the backend
            const statPlatform = document.getElementById("stat-platform");
            if (statPlatform) statPlatform.innerText = "N/A";
            
            document.getElementById("stat-certs").innerText = selectedStudentProfile.certifications_count;
            
            modal.classList.remove("hide");
            
            // If there's chart rendering logic for the profile, trigger it here
            if (typeof renderProfileCharts === "function") {
                renderProfileCharts(selectedStudentProfile);
            }
        }
    });
}

window.closeModal = function() {
    const m = document.getElementById("student-modal");
    if (m) m.classList.add("hide");
};

const editForm = document.getElementById("edit-metrics-form");
if (editForm) {
    const attendedInput = document.getElementById("edit-attended");
    const totalInput = document.getElementById("edit-total-classes");
    
    // Validate attended <= total
    totalInput.addEventListener("input", () => attendedInput.max = totalInput.value);
    
    editForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!selectedStudentProfile || !currentSubjectId) return;
        
        const attended = parseInt(attendedInput.value);
        const totalClasses = parseInt(totalInput.value);
        const cie1 = parseFloat(document.getElementById("edit-cie1").value);
        const cie2Str = document.getElementById("edit-cie2").value;
        const cie2 = cie2Str ? parseFloat(cie2Str) : null;
        
        if (attended > totalClasses) {
            alert("Attended classes cannot exceed total classes!");
            return;
        }
        
        try {
            // Need record_id? The payload has student_id. We'll find record_id if available or change API.
            // Wait, we need to fetch the record_id or update the API to use student_id.
            // Let's modify the endpoint URL to use student_id & subject_id. Wait, I wrote `PUT /api/teacher/student/<record_id>`.
            // Let's pass the student_id and subject_id instead of record_id in the body, and I will fix the backend.
            // Actually, `selectedStudentProfile` doesn't have record_id. Let's hit `/api/teacher/student/update`.
            
            const res = await fetch(`${API_BASE_URL}/teacher/student/update`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    student_id: selectedStudentProfile.student_id,
                    subject_id: parseInt(currentSubjectId),
                    attended_classes: attended,
                    total_classes: totalClasses,
                    cie1_marks: cie1,
                    cie2_marks: cie2
                })
            });
            
            if (res.ok) {
                const attPercent = totalClasses > 0 ? (attended / totalClasses) * 100 : 0;
                selectedStudentProfile.attendance = parseFloat(attPercent.toFixed(1));
                
                getSimEl("sim-attendance-slider").value = selectedStudentProfile.attendance;
                getSimEl("sim-attendance-val").innerText = `${selectedStudentProfile.attendance}%`;
                getSimEl("base-attendance-display").innerText = `Baseline: ${selectedStudentProfile.attendance}%`;
                
                closeEditModal();
                debounceSimulation();
                
                setTimeout(() => loadClassRoster(currentSubjectId), 500);
            } else {
                const data = await res.json();
                alert(data.error || "Failed to update student metrics.");
            }
        } catch (err) {
            console.error("Update error:", err);
            alert("Error updating student data.");
        }
    });
}


window.closeEditModal = function() {
    const m = document.getElementById("edit-metrics-modal");
    if (m) m.classList.add("hide");
};

// =====================================================================
// FILTERS & SYSTEM ACTIONS
// =====================================================================
document.getElementById("filter-bottom-10").addEventListener("click", () => {
    if (!completeClassRoster.length) return;
    const sorted = [...completeClassRoster].sort((a, b) => a.predicted_score - b.predicted_score);
    renderHeatmap(sorted.slice(0, Math.ceil(sorted.length * 0.10)));
    document.getElementById("show-all-btn").classList.remove("hide");
});

document.getElementById("show-all-btn").addEventListener("click", () => {
    renderHeatmap(completeClassRoster);
    document.getElementById("show-all-btn").classList.add("hide");
});

document.getElementById("student-search").addEventListener("input", (e) => {
    const query = e.target.value.toLowerCase().trim();
    renderHeatmap(completeClassRoster.filter(s => s.student_name.toLowerCase().includes(query)));
});

document.getElementById("logout-btn").addEventListener("click", () => {
    window.location.reload();
});


// =====================================================================
// ████████████████  ADMIN CONTROL SUITE  ████████████████
// =====================================================================

// ── MASTER DATA LOADER ──
async function loadAdminConsoleEngine() {
    try {
        // 0. Active Session
        const sessionRes = await fetch(`${API_BASE_URL}/admin/settings/session`);
        if (sessionRes.ok) {
            const data = await sessionRes.json();
            const sessionInput = document.getElementById("admin-session-input");
            if (sessionInput) sessionInput.value = data.active_session || '';
        }

        // 1. Stats counters
        const statsRes = await fetch(`${API_BASE_URL}/admin/stats`);
        if (statsRes.ok) {
            const stats = await statsRes.json();
            animateCounter("adm-stat-users",    stats.users    || 0);
            animateCounter("adm-stat-teachers", stats.teachers || 0);
            animateCounter("adm-stat-subjects", stats.subjects || 0);
            animateCounter("adm-stat-students", stats.students || 0);
        }

        // 2. Users list
        const usersRes = await fetch(`${API_BASE_URL}/admin/users`);
        if (usersRes.ok) {
            const users = await usersRes.json();
            const usersBox = document.getElementById("admin-users-list-box");
            if (usersBox) {
                usersBox.innerHTML = users.length === 0
                    ? '<p class="empty-list-msg">No system users found.</p>'
                    : users.map(u => `
                    <div class="admin-list-row">
                        <div>
                            <strong class="list-uid">UID ${u.user_id}</strong>
                            <span class="list-email"> — ${u.email}</span>
                        </div>
                        <span class="role-pill ${u.role === 'ADMIN' ? 'role-admin' : 'role-teacher'}">${u.role}</span>
                    </div>`).join('');
            }
        }

        // 3. Teachers list with Edit + Delete
        const teachersRes = await fetch(`${API_BASE_URL}/admin/teachers`);
        if (teachersRes.ok) {
            const teachers = await teachersRes.json();
            const teachersBox = document.getElementById("admin-teachers-list-box");
            if (teachersBox) {
                teachersBox.innerHTML = teachers.length === 0
                    ? '<p class="empty-list-msg">No faculty profiles found.</p>'
                    : teachers.map(t => `
                    <div class="admin-list-row">
                        <div>
                            <strong class="list-uid">FID ${t.teacher_id}</strong>
                            <span class="list-email"> — ${t.name}</span>
                            <span class="list-dept">[${t.department}]</span>
                            ${t.user_id ? `<span class="list-uid-note"> UID: ${t.user_id}</span>` : ''}
                        </div>
                        <div class="list-actions">
                            <button onclick="openTeacherEditModal('${t.teacher_id}', '${(t.name||'').replace(/'/g,"\\'")}', '${(t.department||'').replace(/'/g,"\\'")}', '${t.user_id||''}')"
                                class="admin-icon-btn edit-btn" title="Edit Faculty">
                                <i class="fa-solid fa-pen-to-square"></i>
                            </button>
                            <button onclick="removeFacultyProfileInstance('${t.teacher_id}')"
                                class="admin-icon-btn delete-btn" title="Delete Faculty">
                                <i class="fa-solid fa-trash-can"></i>
                            </button>
                        </div>
                    </div>`).join('');
            }

            // Populate teacher dropdown in mapper
            const assignTeacherSel = document.getElementById("adm-assign-teacher");
            if (assignTeacherSel) {
                assignTeacherSel.innerHTML = '<option value="" disabled selected>-- Select Faculty --</option>' +
                    teachers.map(t => `<option value="${t.teacher_id}">${t.name} [${t.department}]</option>`).join('');
            }
        }

        // 4. Subjects for student enroll form
        const subsRes = await fetch(`${API_BASE_URL}/admin/subjects`);
        if (subsRes.ok) {
            const subjects = await subsRes.json();
            const subSel = document.getElementById("adm-std-subject");
            if (subSel) {
                subSel.innerHTML = '<option value="" disabled selected>-- Select Subject --</option>' +
                    subjects.map(s => `<option value="${s.subject_id}">[Sem ${s.semester}] ${s.subject_name}</option>`).join('');
            }
        }

        // 5. Semester filters (mapper + audit)
        await loadSemesterFilters();

        // 6. Student roster
        const studentsRes = await fetch(`${API_BASE_URL}/admin/students`);
        if (studentsRes.ok) {
            const students = await studentsRes.json();
            const studentsBox = document.getElementById("admin-students-list-box");
            if (studentsBox) {
                studentsBox.innerHTML = students.length === 0
                    ? '<p class="empty-list-msg">No student records found.</p>'
                    : students.map(s => {
                        let scoreColor = '#10b981';
                        let scoreVal = s.predicted_score !== undefined ? Number(s.predicted_score).toFixed(1) : '--';
                        if (s.predicted_score < 50) scoreColor = '#ef4444';
                        else if (s.predicted_score < 80) scoreColor = '#f59e0b';
                        
                        return `
                    <div class="admin-list-row">
                        <div>
                            <strong>${s.student_name}</strong>
                            <span class="list-email"> (${s.student_id})</span>
                            <div class="list-meta">MCA Program • Sem ${s.semester} • SubID ${s.subject_id} • Att: ${s.attendance_percentage}%</div>
                        </div>
                        <div style="display:flex; align-items:center; gap: 1rem;">
                            <div style="text-align:right;">
                                <div style="font-weight:700; font-size:1.1rem; color:${scoreColor};">${scoreVal}%</div>
                                <div style="font-size:0.75rem; color:#64748b; margin-top:-2px;">Predicted</div>
                            </div>
                            <button onclick="dropStudentRecordInstance(${s.record_id})" class="admin-icon-btn delete-btn" title="Remove">
                                <i class="fa-solid fa-user-minus"></i>
                            </button>
                        </div>
                    </div>`;
                    }).join('');
            }
        }

        // 6. Assignments list (loaded separately but also here)
        loadAssignmentsList();
        
        // 7. Upload History
        loadUploadsList();


        // 8. Global Insights (Overview)
        const globalRes = await fetch(`${API_BASE_URL}/admin/global-insights`);
        if (globalRes.ok) {
            const globalData = await globalRes.json();
            const gGreen = document.getElementById("global-green-count");
            const gYellow = document.getElementById("global-yellow-count");
            const gRed = document.getElementById("global-red-count");
            if (gGreen) gGreen.innerText = globalData.global_green || 0;
            if (gYellow) gYellow.innerText = globalData.global_yellow || 0;
            if (gRed) gRed.innerText = globalData.global_red || 0;
            
            buildGlobalDonutChart(globalData.global_green || 0, globalData.global_yellow || 0, globalData.global_red || 0);
            renderGlobalInsightsTable(globalData.subjects || []);
        }

    } catch (err) {
        console.error("Admin console load failed:", err);
    }
}

// ── SEMESTER FILTERS (mapper + audit) ──
async function loadSemesterFilters() {
    try {
        const semsRes = await fetch(`${API_BASE_URL}/admin/semesters`);
        const sems    = await semsRes.json();

        const mapperSemSel = document.getElementById("adm-assign-sem-filter");
        if (mapperSemSel) {
            mapperSemSel.innerHTML = '<option value="">-- All Semesters --</option>' +
                sems.map(s => `<option value="${s}">Semester ${s}</option>`).join('');
        }

        const auditSemSel = document.getElementById("audit-sem-select");
        if (auditSemSel) {
            auditSemSel.innerHTML = '<option value="" disabled selected>-- Choose Semester --</option>' +
                sems.map(s => `<option value="${s}">Semester ${s}</option>`).join('');
        }

        await loadSubjectsForMapper('');
    } catch (err) {
        console.error("Failed to load semester filters:", err);
    }
}

// ── SUBJECTS FOR MAPPER DROPDOWN ──
async function loadSubjectsForMapper(semester) {
    const assignSubSel = document.getElementById("adm-assign-subject");
    if (!assignSubSel) return;
    try {
        const url = semester ? `${API_BASE_URL}/admin/subjects/${semester}` : `${API_BASE_URL}/admin/subjects`;
        const res = await fetch(url);
        const subjects = await res.json();
        assignSubSel.innerHTML = '<option value="" disabled selected>-- Select Subject --</option>' +
            subjects.map(s => `<option value="${s.subject_id}">[Sem ${s.semester !== undefined ? s.semester : ''}] ${s.subject_name}</option>`).join('');
    } catch (err) {
        console.error("Failed to load subjects for mapper:", err);
    }
}

// Semester filter change → reload subjects for mapper
const mapperSemFilterEl = document.getElementById("adm-assign-sem-filter");
if (mapperSemFilterEl) {
    mapperSemFilterEl.addEventListener("change", (e) => loadSubjectsForMapper(e.target.value));
}

// ── LOAD ASSIGNMENTS LIST ──
async function loadAssignmentsList() {
    const box = document.getElementById("admin-assignments-list-box");
    if (!box) return;
    box.innerHTML = '<p class="empty-list-msg"><i class="fa-solid fa-spinner fa-spin"></i> Loading...</p>';
    try {
        const res         = await fetch(`${API_BASE_URL}/admin/assignments`);
        const assignments = await res.json();
        if (!res.ok || assignments.length === 0) {
            box.innerHTML = '<p class="empty-list-msg">No course assignments found. Use the form to create mappings.</p>';
            return;
        }
        box.innerHTML = assignments.map(a => `
            <div class="admin-list-row assignment-row">
                <div>
                    <div class="assignment-badges">
                        <span class="assignment-badge teacher-badge">
                            <i class="fa-solid fa-chalkboard-user"></i> ${a.teacher_name || `Teacher #${a.teacher_id}`}
                        </span>
                        <i class="fa-solid fa-arrow-right" style="color:#cbd5e1;font-size:0.75rem;"></i>
                        <span class="assignment-badge subject-badge">
                            <i class="fa-solid fa-book"></i> ${a.subject_name || `Subject #${a.subject_id}`}
                        </span>
                        <span class="sem-pill">Sem ${a.semester}</span>
                    </div>
                    <div class="list-meta" style="margin-top:4px;">Assignment ID: ${a.assignment_id}</div>
                </div>
                <button onclick="deleteAssignment(${a.assignment_id})" class="admin-icon-btn delete-btn" title="Remove Assignment">
                    <i class="fa-solid fa-unlink"></i>
                </button>
            </div>`).join('');
    } catch (err) {
        box.innerHTML = '<p style="color:#ef4444;padding:1rem;">Error loading assignments.</p>';
        console.error("Assignments load error:", err);
    }
}

// ── GLOBAL INSIGHTS CHART & TABLE ──
function buildGlobalDonutChart(green, yellow, red) {
    const ctx = document.getElementById("globalDonutChart");
    if (!ctx) return;
    if (globalDonutChartInstance) globalDonutChartInstance.destroy();
    
    if (green === 0 && yellow === 0 && red === 0) {
        globalDonutChartInstance = new Chart(ctx.getContext("2d"), {
            type: "doughnut",
            data: {
                labels: ["No Data"],
                datasets: [{ data: [1], backgroundColor: ["#e2e8f0"], borderWidth: 0 }]
            },
            options: { responsive: true, maintainAspectRatio: false, cutout: "75%", plugins: { tooltip: {enabled: false}, legend: { display: false } } }
        });
        return;
    }

    globalDonutChartInstance = new Chart(ctx.getContext("2d"), {
        type: "doughnut",
        data: {
            labels: ["Safe Zone", "Watch Zone", "Critical Zone"],
            datasets: [{ data: [green, yellow, red], backgroundColor: ["#10b981", "#f59e0b", "#ef4444"], borderWidth: 2 }]
        },
        options: {
            responsive: true, maintainAspectRatio: false, cutout: "75%",
            plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } }
        }
    });
}

function renderGlobalInsightsTable(subjects) {
    const tbody = document.getElementById("global-insights-tbody");
    if (!tbody) return;
    if (subjects.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="audit-empty-row">No active subjects with student data.</td></tr>';
        return;
    }
    
    tbody.innerHTML = subjects.map(s => {
        return `<tr>
            <td style="font-weight:600; color:#4f46e5;">Sem ${s.semester}</td>
            <td style="font-weight:600; color:#1e293b;">${s.subject_name}</td>
            <td>${s.total}</td>
            <td style="color:#10b981; font-weight:600;">${s.green}</td>
            <td style="color:#f59e0b; font-weight:600;">${s.yellow}</td>
            <td style="color:#ef4444; font-weight:600;">${s.red}</td>
            <td style="font-weight:700;">${s.avg_score}%</td>
        </tr>`;
    }).join('');
}

// ── ANIMATED COUNTER ──
function animateCounter(elementId, targetValue) {
    const el = document.getElementById(elementId);
    if (!el) return;
    const start    = parseInt(el.innerText) || 0;
    const duration = 600;
    const t0       = performance.now();
    (function update(now) {
        const p = Math.min((now - t0) / duration, 1);
        el.innerText = Math.round(start + (targetValue - start) * p);
        if (p < 1) requestAnimationFrame(update);
    })(performance.now());
}

// ─────────────────────────────────────────
// DELETE HANDLERS
// ─────────────────────────────────────────
window.removeFacultyProfileInstance = async function(id) {
    if (!confirm("Delete this faculty profile? Their course assignments will also be removed.")) return;
    const res = await fetch(`${API_BASE_URL}/admin/teachers/${id}`, { method: "DELETE" });
    if (res.ok) { showAdminToast("Faculty profile deleted.", "success"); loadAdminConsoleEngine(); }
    else { const d = await res.json(); showAdminToast(d.error || "Delete failed.", "error"); }
};

window.dropStudentRecordInstance = async function(id) {
    if (!confirm("Remove this student record from the tracking matrix?")) return;
    const res = await fetch(`${API_BASE_URL}/admin/students/${id}`, { method: "DELETE" });
    if (res.ok) { showAdminToast("Student record removed.", "success"); loadAdminConsoleEngine(); }
    else { const d = await res.json(); showAdminToast(d.error || "Delete failed.", "error"); }
};

window.deleteAssignment = async function(id) {
    if (!confirm("Remove this course assignment? The faculty member will lose access to this subject.")) return;
    const res = await fetch(`${API_BASE_URL}/admin/assignments/${id}`, { method: "DELETE" });
    if (res.ok) { showAdminToast("Assignment removed.", "success"); loadAssignmentsList(); loadAdminConsoleEngine(); }
    else { const d = await res.json(); showAdminToast(d.error || "Failed to remove assignment.", "error"); }
};

// ─────────────────────────────────────────
// UPLOAD HISTORY & ROLLBACK
// ─────────────────────────────────────────
async function loadUploadsList() {
    const res = await fetch(`${API_BASE_URL}/admin/uploads`);
    const box = document.getElementById("admin-uploads-list-box");
    if (!box) return;
    if (res.ok) {
        const data = await res.json();
        box.innerHTML = data.length === 0
            ? '<p class="empty-list-msg">No import history found.</p>'
            : data.map(b => `
            <div class="admin-list-row" style="align-items: center;">
                <div>
                    <strong><i class="fa-solid fa-file-csv" style="color:#10b981;"></i> ${b.filename}</strong>
                    <div class="list-meta">Sem ${b.semester} • ${b.records_inserted} records • Session: ${b.academic_session} • ${b.upload_time}</div>
                </div>
                <button onclick="deleteUploadBatch(${b.batch_id})" class="admin-icon-btn delete-btn" title="Rollback Batch" style="background:#fee2e2; color:#ef4444; border:1px solid #fca5a5;">
                    <i class="fa-solid fa-trash-can"></i> Rollback
                </button>
            </div>`).join('');
    } else {
        box.innerHTML = '<p class="empty-list-msg">Error loading history.</p>';
    }
}

window.deleteUploadBatch = async function(batchId) {
    if (confirm("DANGER: Are you sure you want to rollback this CSV upload? This will permanently delete ALL student subject records created during this specific import. This action cannot be undone.")) {
        const res = await fetch(`${API_BASE_URL}/admin/uploads/${batchId}`, { method: "DELETE" });
        if (res.ok) { 
            showAdminToast("Batch reverted successfully. Roster updated.", "success"); 
            loadAdminConsoleEngine(); 
        }
        else { 
            const d = await res.json(); 
            showAdminToast(d.error || "Failed to rollback batch.", "error"); 
        }
    }
};

// ─────────────────────────────────────────
// FORM HANDLERS
// ─────────────────────────────────────────

window.updateActiveSession = async function() {
    const newSession = document.getElementById("admin-session-input").value.trim();
    if (!newSession) {
        showAdminToast("Session name cannot be empty.", "error");
        return;
    }
    const res = await fetch(`${API_BASE_URL}/admin/settings/session`, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active_session: newSession })
    });
    if (res.ok) {
        showAdminToast(`Session switched to ${newSession} successfully.`, "success");
        loadAdminConsoleEngine(); // Reload all data for the new session
    } else {
        const d = await res.json();
        showAdminToast(d.error || "Failed to switch session.", "error");
    }
};

// Create User Login
document.getElementById("admin-user-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email    = document.getElementById("adm-user-email").value;
    const password = document.getElementById("adm-user-password").value;
    const role     = document.getElementById("adm-user-role").value;
    const res = await fetch(`${API_BASE_URL}/admin/users`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, role })
    });
    if (res.ok) {
        showAdminToast("Login account created.", "success");
        e.target.reset(); loadAdminConsoleEngine();
    } else {
        const d = await res.json();
        showAdminToast(d.error || "Failed to create account.", "error");
    }
});

// Onboard Faculty Profile (Unified)
document.getElementById("admin-teacher-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email      = document.getElementById("adm-teacher-email").value;
    const password   = document.getElementById("adm-teacher-password").value;
    const name       = document.getElementById("adm-teacher-name").value;
    const department = document.getElementById("adm-teacher-dept").value;
    const res = await fetch(`${API_BASE_URL}/admin/teachers`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, name, department })
    });
    if (res.ok) {
        showAdminToast("Faculty profile onboarded securely.", "success");
        e.target.reset(); loadAdminConsoleEngine();
    } else {
        const d = await res.json();
        showAdminToast(d.error || "Failed to create profile.", "error");
    }
});

// Create Subject
document.getElementById("admin-subject-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const subject_name = document.getElementById("adm-subj-name").value;
    const semester = parseInt(document.getElementById("adm-subj-sem").value);
    
    // Strict odd/even validation based on the active session
    const activeSessionStr = document.getElementById("admin-session-input").value.toLowerCase();
    const isOddSession = activeSessionStr.includes("odd");
    const isEvenSession = activeSessionStr.includes("even");

    if (isOddSession && semester % 2 === 0) {
        showAdminToast("Cannot add an EVEN semester subject during an ODD session.", "error");
        return;
    }
    if (isEvenSession && semester % 2 !== 0) {
        showAdminToast("Cannot add an ODD semester subject during an EVEN session.", "error");
        return;
    }
    
    const res = await fetch(`${API_BASE_URL}/admin/subjects`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subject_name, semester })
    });
    
    if (res.ok) {
        showAdminToast("Subject created successfully.", "success");
        e.target.reset();
        await loadSubjectsForMapper('');
        loadAdminConsoleEngine();
    } else {
        const d = await res.json();
        showAdminToast(d.error || "Failed to create subject.", "error");
    }
});

// Create Assignment (Academic Mapper)
document.getElementById("admin-assignment-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const teacher_id = document.getElementById("adm-assign-teacher").value;
    const subject_id = document.getElementById("adm-assign-subject").value;
    if (!teacher_id || !subject_id) {
        showAdminToast("Select both a faculty member and a subject.", "error"); return;
    }
    const res = await fetch(`${API_BASE_URL}/admin/assignments`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ teacher_id: teacher_id, subject_id: parseInt(subject_id) })
    });
    if (res.ok) {
        showAdminToast("Course assignment created.", "success");
        e.target.reset();
        await loadSubjectsForMapper('');
        loadAssignmentsList();
        loadAdminConsoleEngine();
    } else {
        const d = await res.json();
        showAdminToast(d.error || "Assignment failed.", "error");
    }
});



// CSV Batch Upload Interceptor
document.getElementById("admin-upload-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById("adm-upload-file");
    if (!fileInput.files || fileInput.files.length === 0) {
        showAdminToast("Please select a CSV file first.", "error"); return;
    }
    
    const file = fileInput.files[0];
    const reader = new FileReader();
    reader.onload = function(e) {
        const text = e.target.result;
        const firstLine = text.split('\n')[0];
        const headers = firstLine.split(',').map(h => h.trim());
        
        // Populate dropdowns in the mapper modal
        const selects = ['map-rollno', 'map-name', 'map-semester', 'map-prev-score', 'map-study-hours'];
        selects.forEach(id => {
            const select = document.getElementById(id);
            select.innerHTML = '<option value="" disabled selected>-- Select Column --</option>';
            headers.forEach(h => {
                if (h) {
                    const opt = document.createElement('option');
                    opt.value = h;
                    opt.textContent = h;
                    select.appendChild(opt);
                }
            });
        });
        
        document.getElementById('column-mapper-modal').classList.remove('hide');
    };
    reader.readAsText(file);
});

function closeMapperModal() {
    document.getElementById('column-mapper-modal').classList.add('hide');
}

// Handle actual mapped submission
document.getElementById('column-mapper-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const mapping = {
        RollNo: document.getElementById('map-rollno').value,
        Name: document.getElementById('map-name').value,
        Semester: document.getElementById('map-semester').value,
        Previous_Score: document.getElementById('map-prev-score').value,
        Weekly_Study_Hours: document.getElementById('map-study-hours').value
    };
    
    const fileInput = document.getElementById("adm-upload-file");
    const formData  = new FormData();
    formData.append("file", fileInput.files[0]);
    formData.append("mapping", JSON.stringify(mapping));
    
    const btn = document.getElementById("btn-confirm-mapping");
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing...';
    
    try {
        const res  = await fetch(`${API_BASE_URL}/admin/students/upload`, { method: "POST", body: formData });
        const data = await res.json();
        if (res.ok) {
            showAdminToast(data.message || "CSV uploaded.", "success");
            document.getElementById("admin-upload-form").reset();
            const display = document.getElementById("adm-file-name-display");
            if (display) display.innerHTML = '<i class="fa-solid fa-cloud-arrow-up fa-2x" style="color:#64748b; margin-bottom: 10px; display:block;"></i><span style="font-weight:600; color:#475569;">Click to select CSV master roster</span>';
            loadAdminConsoleEngine();
            closeMapperModal();
        } else {
            showAdminToast(data.error || "Upload failed.", "error");
        }
    } catch (err) {
        showAdminToast("Network error during upload.", "error");
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
});


// CSV file name display
const uploadInput = document.getElementById("adm-upload-file");
if (uploadInput) {
    uploadInput.addEventListener("change", () => {
        const display = document.getElementById("csv-filename-display");
        if (display && uploadInput.files.length > 0) {
            display.innerHTML = `<i class="fa-solid fa-file-csv" style="color:#10b981;"></i> ${uploadInput.files[0].name}`;
        }
    });
}

// ─────────────────────────────────────────
// TEACHER EDIT MODAL
// ─────────────────────────────────────────
window.openTeacherEditModal = function(id, name, dept, userId) {
    document.getElementById("edit-teacher-id").value       = id;
    document.getElementById("edit-teacher-name").value     = name;
    document.getElementById("edit-teacher-dept").value     = dept;
    document.getElementById("edit-teacher-user-id").value  = (userId && userId !== 'null') ? userId : '';
    document.getElementById("edit-teacher-modal-meta").innerText = `Editing Faculty ID: ${id}`;
    document.getElementById("teacher-edit-modal").classList.remove("hide");
};

window.closeTeacherEditModal = function() {
    document.getElementById("teacher-edit-modal").classList.add("hide");
};

const teacherEditForm = document.getElementById("teacher-edit-form");
if (teacherEditForm) {
    teacherEditForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const id     = document.getElementById("edit-teacher-id").value;
        const name   = document.getElementById("edit-teacher-name").value;
        const dept   = document.getElementById("edit-teacher-dept").value;
        const userId = document.getElementById("edit-teacher-user-id").value;
        const res = await fetch(`${API_BASE_URL}/admin/teachers/${id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, department: dept, user_id: userId ? parseInt(userId) : null })
        });
        if (res.ok) {
            showAdminToast("Faculty profile updated.", "success");
            closeTeacherEditModal();
            loadAdminConsoleEngine();
        } else {
            const d = await res.json();
            showAdminToast(d.error || "Update failed.", "error");
        }
    });
}

// ─────────────────────────────────────────
// ML AUDIT PANEL
// ─────────────────────────────────────────
async function initAuditPanel() {
    const auditSemSel = document.getElementById("audit-sem-select");
    if (auditSemSel && auditSemSel.options.length <= 1) {
        await loadSemesterFilters();
    }
}

const auditSemEl = document.getElementById("audit-sem-select");
if (auditSemEl) {
    auditSemEl.addEventListener("change", (e) => {
        const runBtn = document.getElementById("run-audit-btn");
        if (runBtn) runBtn.disabled = !e.target.value;
    });
}

const runAuditBtn = document.getElementById("run-audit-btn");
if (runAuditBtn) {
    runAuditBtn.addEventListener("click", async () => {
        const sem = document.getElementById("audit-sem-select").value;
        if (!sem) return;

        document.getElementById("audit-loading-state").classList.remove("hide");
        document.getElementById("audit-results-card").classList.add("hide");
        document.getElementById("audit-summary-ribbon").classList.add("hide");
        runAuditBtn.disabled  = true;
        runAuditBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Running...';

        try {
            const res      = await fetch(`${API_BASE_URL}/predict/batch/semester/${sem}`);
            const data     = await res.json();
            const students = data.students || [];
            auditRosterCache = students;

            const green  = students.filter(s => s.tier === "Green").length;
            const yellow = students.filter(s => s.tier === "Yellow").length;
            const red    = students.filter(s => s.tier === "Red").length;
            const avg    = students.length > 0
                ? (students.reduce((a, s) => a + s.predicted_score, 0) / students.length).toFixed(1)
                : '--';

            document.getElementById("audit-green-count").innerText  = green;
            document.getElementById("audit-yellow-count").innerText = yellow;
            document.getElementById("audit-red-count").innerText    = red;
            document.getElementById("audit-avg-score").innerText    = `${avg}%`;
            document.getElementById("audit-summary-ribbon").classList.remove("hide");

            renderAuditTable(students);
            const badge = document.getElementById("audit-total-badge");
            if (badge) badge.innerText = `(${students.length} students)`;
            document.getElementById("audit-results-card").classList.remove("hide");
            const filter = document.getElementById("audit-tier-filter");
            if (filter) filter.value = "all";

        } catch (err) {
            showAdminToast("Failed to run audit. Check backend.", "error");
            console.error(err);
        } finally {
            document.getElementById("audit-loading-state").classList.add("hide");
            runAuditBtn.disabled  = false;
            runAuditBtn.innerHTML = '<i class="fa-solid fa-play"></i> Run Audit';
        }
    });
}

function renderAuditTable(students) {
    const tbody = document.getElementById("audit-results-tbody");
    if (!tbody) return;
    if (students.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="audit-empty-row">No students found for this semester.</td></tr>';
        return;
    }
    tbody.innerHTML = students.map(s => {
        const tc = s.tier === 'Green' ? 'tier-green' : s.tier === 'Yellow' ? 'tier-yellow' : 'tier-red';
        return `<tr>
            <td class="td-id">${s.student_id}</td>
            <td class="td-name">${s.student_name}</td>
            <td>${Math.round(s.attendance)}%</td>
            <td class="td-score">${s.predicted_score}%</td>
            <td><span class="tier-badge ${tc}">${s.tier}</span></td>
        </tr>`;
    }).join('');
}

window.filterAuditTable = function() {
    const val = document.getElementById("audit-tier-filter").value;
    renderAuditTable(val === "all" ? auditRosterCache : auditRosterCache.filter(s => s.tier === val));
};

// ─────────────────────────────────────────
// TOAST NOTIFICATION
// ─────────────────────────────────────────
function showAdminToast(message, type = "success") {
    document.querySelectorAll(".admin-toast").forEach(t => t.remove());
    const toast = document.createElement("div");
    toast.className = `admin-toast admin-toast-${type}`;
    toast.innerHTML = `<i class="fa-solid ${type === 'success' ? 'fa-circle-check' : 'fa-circle-exclamation'}"></i><span>${message}</span>`;
    document.body.appendChild(toast);
    setTimeout(() => toast.classList.add("admin-toast-show"), 10);
    setTimeout(() => { toast.classList.remove("admin-toast-show"); setTimeout(() => toast.remove(), 300); }, 3500);
}

// ── SESSION MANAGEMENT ──
window.updateActiveSession = async function() {
    const inputEl = document.getElementById("admin-session-input");
    if (!inputEl) return;
    const newSession = inputEl.value.trim();
    if (!newSession) {
        showAdminToast("Session name cannot be empty.", "error");
        return;
    }
    
    try {
        const res = await fetch(`${API_BASE_URL}/admin/settings/session`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ active_session: newSession })
        });
        
        if (res.ok) {
            showAdminToast("Academic session updated. Refreshing data...", "success");
            loadAdminConsoleEngine(); // Reload all admin data
        } else {
            const data = await res.json();
            showAdminToast(data.error || "Failed to update session.", "error");
        }
    } catch (err) {
        console.error("Session update error:", err);
        showAdminToast("System error occurred.", "error");
    }
};
// =====================================================================
// PEER STUDY GROUPS (K-MEANS)
// =====================================================================
function closeClusterModal() {
    document.getElementById("cluster-modal").classList.add("hide");
}

async function generateStudyGroups() {
    if (!currentSubjectId) {
        alert("Please select a subject first.");
        return;
    }
    
    const modal = document.getElementById("cluster-modal");
    const loader = document.getElementById("cluster-loader");
    const content = document.getElementById("cluster-content");
    
    modal.classList.remove("hide");
    loader.classList.remove("hide");
    content.innerHTML = "";
    
    try {
        const res = await fetch(`${API_BASE_URL}/predict/cluster/${currentSubjectId}`);
        const data = await res.json();
        
        loader.classList.add("hide");
        
        if (!res.ok) throw new Error(data.error || "Failed to cluster");
        if (!data.study_groups || data.study_groups.length === 0) {
            content.innerHTML = "<p>Not enough students to form groups.</p>";
            return;
        }
        
        let html = "";
        data.study_groups.forEach((group, i) => {
            const colors = ["#10b981", "#3b82f6", "#f59e0b", "#ef4444"];
            const bgColors = ["#ecfdf5", "#eff6ff", "#fffbeb", "#fef2f2"];
            const color = colors[i % colors.length];
            const bgColor = bgColors[i % bgColors.length];
            
            html += `
                <div style="flex: 1; min-width: 200px; background: white; border: 1px solid #e5e7eb; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
                    <div style="background: ${bgColor}; padding: 1rem; border-bottom: 2px solid ${color};">
                        <h3 style="margin: 0; color: ${color}; font-size: 1.1rem;">${group.group_name}</h3>
                        <div style="font-size: 0.85rem; color: #6b7280; margin-top: 4px;">Avg Score: ${group.avg_score}%</div>
                        <div style="font-size: 0.85rem; color: #6b7280;">${group.students.length} Students</div>
                    </div>
                    <div style="padding: 1rem; max-height: 300px; overflow-y: auto;">
                        <ul style="list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px;">
            `;
            
            group.students.forEach(s => {
                html += `
                    <li style="display: flex; justify-content: space-between; align-items: center; padding: 8px; background: #f9fafb; border-radius: 6px; font-size: 0.9rem;">
                        <span style="font-weight: 500; color: #374151;">${s.student_name}</span>
                        <span style="color: #6b7280; font-size: 0.8rem;">${s.predicted_score}%</span>
                    </li>
                `;
            });
            
            html += `
                        </ul>
                    </div>
                </div>
            `;
        });
        
        content.innerHTML = html;
        
    } catch (e) {
        loader.classList.add("hide");
        content.innerHTML = `<div style="color: #ef4444; padding: 1rem;"><i class="fa-solid fa-triangle-exclamation"></i> ${e.message}</div>`;
    }
}
