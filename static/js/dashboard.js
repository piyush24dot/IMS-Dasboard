document.addEventListener('DOMContentLoaded', function () {
    // --- Scroll Reveal Logic ---
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
            }
        });
    }, { threshold: 0.1 });
    document.querySelectorAll('.reveal-on-scroll').forEach((el) => observer.observe(el));

    // --- View Switching Logic ---
    const carouselBtn = document.getElementById('carouselViewBtn');
    const listBtn = document.getElementById('listViewBtn');
    const carouselContainer = document.getElementById('carouselViewContainer');
    const listContainer = document.getElementById('listViewContainer');

    const pillBg = document.getElementById('pillBg');
    const viewSwitcher = document.getElementById('viewSwitcher');

    function updatePill(activeBtn) {
        if (!pillBg || !activeBtn) return;
        const rect = activeBtn.getBoundingClientRect();
        const parentRect = viewSwitcher.getBoundingClientRect();

        pillBg.style.width = `${rect.width}px`;
        pillBg.style.transform = `translateX(${rect.left - parentRect.left - 4}px)`; // -4 for padding
    }

    function setView(view) {
        const activeBtn = view === 'list' ? listBtn : carouselBtn;
        if (view === 'list') {
            carouselContainer.classList.add('hidden');
            listContainer.classList.remove('hidden');
            carouselBtn.classList.remove('active');
            listBtn.classList.add('active');
        } else {
            listContainer.classList.add('hidden');
            carouselContainer.classList.remove('hidden');
            listBtn.classList.remove('active');
            carouselBtn.classList.add('active');
            requestAnimationFrame(updateCarousel);
            setTimeout(renderCharts, 100);
        }
        updatePill(activeBtn);
        localStorage.setItem('dashboard_view', view);
    }

    if (carouselBtn && listBtn) {
        carouselBtn.addEventListener('click', () => setView('carousel'));
        listBtn.addEventListener('click', () => setView('list'));
    }

    const savedView = localStorage.getItem('dashboard_view') || 'carousel';
    setView(savedView);

    // --- Carousel Logic ---
    const track = document.getElementById('carouselTrack');
    const prevBtn = document.getElementById('prevBtn');
    const nextBtn = document.getElementById('nextBtn');
    const slides = document.querySelectorAll('.carousel-slide');
    let index = parseInt(localStorage.getItem('carousel_index')) || 0;

    function updateCarousel() {
        if (slides.length === 0) return;
        const slideWidth = slides[0].offsetWidth + 32; // width + gap
        if (track) {
            track.style.transform = `translateX(-${index * slideWidth}px)`;
        }
        localStorage.setItem('carousel_index', index);
    }

    function getVisibleSlides() {
        if (window.innerWidth <= 768) return 1;
        if (window.innerWidth <= 1200) return 2;
        return 3;
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            const visible = getVisibleSlides();
            if (index < slides.length - visible) {
                index++;
                updateCarousel();
            }
        });
    }

    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            if (index > 0) {
                index--;
                updateCarousel();
            }
        });
    }

    requestAnimationFrame(updateCarousel);
    window.addEventListener('resize', updateCarousel);

    // --- ApexCharts Sparkline Logic ---
    let chartsRendered = false;

    function renderCharts() {
        if (chartsRendered) return;

        const commonOptions = {
            chart: {
                type: 'area',
                height: 60,
                sparkline: { enabled: true },
                animations: { enabled: false } // Disable animation for performance
            },
            stroke: { curve: 'smooth', width: 2 },
            fill: { opacity: 0.3 },
            tooltip: { fixed: { enabled: false }, x: { show: false }, y: { title: { formatter: () => '' } }, marker: { show: false } }
        };

        // Initialize CPU Charts
        document.querySelectorAll('[id^="chart-cpu-"]').forEach(el => {
            if (el._chart) el._chart.destroy(); // Cleanup existing
            el.innerHTML = ''; // Clear container to prevent duplicates

            const percent = parseInt(el.dataset.percent) || 0;
            const data = Array.from({ length: 10 }, () => Math.floor(Math.random() * (percent + 10)));
            data[9] = percent;

            const chart = new ApexCharts(el, {
                ...commonOptions,
                series: [{ data: data }],
                colors: ['#0ea5e9'] // Sky Blue
            });
            chart.render();
            el._chart = chart; // Store instance
        });

        // Initialize Memory Charts
        document.querySelectorAll('[id^="chart-mem-"]').forEach(el => {
            if (el._chart) el._chart.destroy();
            el.innerHTML = '';

            const percent = parseInt(el.dataset.percent) || 0;
            const data = Array.from({ length: 10 }, () => Math.floor(Math.random() * (percent + 10)));
            data[9] = percent;

            const chart = new ApexCharts(el, {
                ...commonOptions,
                series: [{ data: data }],
                colors: ['#8b5cf6'] // Violet
            });
            chart.render();
            el._chart = chart;
        });

        chartsRendered = true;
    }

    // --- Aggregate Charts (Stacked Area / Line / Bar) ---
    // State to hold history for aggregate charts
    let cpuHistory = {};
    let memHistory = {};
    let aggChartsInitialized = false;
    let aggCpuChart, aggMemChart;
    // Modes: 'stacked' (default), 'line', 'bar'
    let currentChartMode = 'stacked';
    const MAX_HISTORY = 30; // 60 seconds history (2s poll)

    // Chart Mode Switcher Logic
    const btnStacked = document.getElementById('btn-view-stacked');
    const btnLine = document.getElementById('btn-view-line');
    const btnBar = document.getElementById('btn-view-bar');
    const chartPillBg = document.getElementById('chartPillBg');
    const chartBtns = [btnStacked, btnLine, btnBar].filter(Boolean); // Safety filter

    function updateChartPill(activeBtn) {
        if (!chartPillBg || !activeBtn) return;
        const rect = activeBtn.getBoundingClientRect();
        // Find parent container to calculate relative position
        const parent = activeBtn.parentElement;
        const parentRect = parent.getBoundingClientRect();

        chartPillBg.style.width = `${rect.width}px`;
        chartPillBg.style.transform = `translateX(${rect.left - parentRect.left - 4}px)`; // -4 padding adj
    }

    if (chartBtns.length > 0) {
        chartBtns.forEach(btn => {
            btn.addEventListener('click', (e) => {
                // 1. Update UI
                chartBtns.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                updateChartPill(btn);

                // 2. Update Logic
                if (btn === btnStacked) currentChartMode = 'stacked';
                if (btn === btnLine) currentChartMode = 'line';
                if (btn === btnBar) currentChartMode = 'bar';

                // 3. Reconfigure Charts
                updateChartConfig();
            });
        });

        // Initialize Pill Position
        setTimeout(() => updateChartPill(btnStacked), 100);
    }

    function updateChartConfig() {
        if (!aggCpuChart || !aggMemChart) return;

        const isBar = currentChartMode === 'bar';
        const isStacked = currentChartMode === 'stacked';

        const commonOptions = {
            chart: {
                type: isBar ? 'bar' : 'lines', // ApexCharts handles type switch
                stacked: isStacked,
                // Bar needs simpler animations usually, but keep consistent
            },
            stroke: {
                width: isBar ? 0 : 2,
                curve: 'smooth'
            },
            fill: {
                type: isStacked ? 'gradient' : 'solid',
                gradient: isStacked ? { opacityFrom: 0.6, opacityTo: 0.1 } : undefined
            },
            dataLabels: { enabled: false }, // Keep clean
            xaxis: {
                labels: { show: isBar }, // Show labels in bar mode
                tooltip: { enabled: false }
            }
        };

        // If switching to Line, we might want lower opacity fill or no fill?
        // Actually for Line mode, solid fill with low opacity is nice "Area" look but unstacked.
        // Or pure line. Let's do pure line for "Comparison" to differentiate from Area.
        if (currentChartMode === 'line') {
            commonOptions.chart.type = 'area'; // Still use area but unstacked for consistency? 
            // User requested "Line chart". Let's try type 'line'.
            commonOptions.chart.type = 'line';
            commonOptions.fill.type = 'solid'; // No gradient
        } else if (currentChartMode === 'stacked') {
            commonOptions.chart.type = 'area';
        }

        aggCpuChart.updateOptions(commonOptions);
        aggMemChart.updateOptions(commonOptions);
    }

    function initAggregateCharts() {
        if (aggChartsInitialized) return;

        const commonAggOptions = {
            chart: {
                type: 'area',
                height: 250,
                stacked: true,
                animations: { enabled: true, easing: 'linear', dynamicAnimation: { speed: 1000 } },
                toolbar: { show: false },
                zoom: { enabled: false }
            },
            dataLabels: { enabled: false },
            stroke: { curve: 'smooth', width: 2 },
            fill: { type: 'gradient', gradient: { opacityFrom: 0.6, opacityTo: 0.1 } },
            xaxis: {
                labels: { show: false },
                tooltip: { enabled: false },
                axisBorder: { show: false },
                axisTicks: { show: false }
            },
            yaxis: {
                labels: { style: { colors: 'var(--color-text-muted)' } },
                max: 100 // Cap at 100% per pod (stacked will exceed 100 which is correct for system load)
                // Actually, for "Cumulative", we might not want a strict max unless we normalize. 
                // Let's leave max auto or set strictly if we know capacity. 
                // For simplicity, auto-scale is best for "cumulative".
            },
            grid: {
                borderColor: 'var(--color-border)',
                strokeDashArray: 4,
                padding: { left: 0, right: 0 }
            },
            theme: { mode: document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light' },
            legend: { show: true, position: 'top', horizontalAlign: 'right' }
        };

        const cpuEl = document.getElementById('aggregate-cpu-chart');
        if (cpuEl) {
            aggCpuChart = new ApexCharts(cpuEl, {
                ...commonAggOptions,
                colors: ['#0ea5e9', '#22d3ee', '#38bdf8', '#7dd3fc'], // Blue/Sky shades
                series: [] // Will start empty
            });
            aggCpuChart.render();
        }

        const memEl = document.getElementById('aggregate-memory-chart');
        if (memEl) {
            aggMemChart = new ApexCharts(memEl, {
                ...commonAggOptions,
                colors: ['#8b5cf6', '#a78bfa', '#c4b5fd', '#ddd6fe'], // Violet/Purple shades
                series: []
            });
            aggMemChart.render();
        }

        aggChartsInitialized = true;
    }

    // Call init immediately (container is in DOM)
    initAggregateCharts();

    // --- Real-Time Polling Logic ---
    function updateDashboard(pods) {
        pods.forEach(pod => {
            // 1. Update Text Fields
            const cpuEl = document.getElementById(`cpu-text-${pod.name}`);
            if (cpuEl) cpuEl.textContent = pod.cpu;

            const memEl = document.getElementById(`mem-text-${pod.name}`);
            if (memEl) memEl.textContent = pod.memory;

            const uptimeEl = document.getElementById(`uptime-${pod.name}`);
            if (uptimeEl) uptimeEl.textContent = pod.uptime;

            const restartsEl = document.getElementById(`restarts-${pod.name}`);
            if (restartsEl) restartsEl.textContent = pod.restarts;

            const lastRestartEl = document.getElementById(`last-restart-${pod.name}`);
            if (lastRestartEl) lastRestartEl.textContent = pod.last_restart;

            const nodeEl = document.getElementById(`node-${pod.name}`);
            if (nodeEl) nodeEl.textContent = pod.node;

            const nodeStatusEl = document.getElementById(`node-status-${pod.name}`);
            if (nodeStatusEl) nodeStatusEl.textContent = pod.node_status;

            // 2. Update Status Pills
            const statusEl = document.getElementById(`status-pill-${pod.name}`);
            if (statusEl) {
                statusEl.textContent = pod.status.toUpperCase();
                // Reset classes
                statusEl.className = 'status-pill';
                if (pod.status === 'Running') {
                    statusEl.classList.add('status-running-pill');
                } else {
                    statusEl.classList.add('status-pending-pill');
                }
            }

            // 3. Update ApexCharts (Sliding Window)
            // CPU Chart
            const cpuChartEl = document.getElementById(`chart-cpu-${pod.name}`);
            if (cpuChartEl && cpuChartEl._chart) {
                const newPercent = pod.cpu_percent;
                const currentSeries = cpuChartEl._chart.w.config.series[0].data;
                const newData = [...currentSeries.slice(1), newPercent];
                cpuChartEl._chart.updateSeries([{ data: newData }]);
            }

            // Memory Chart
            const memChartEl = document.getElementById(`chart-mem-${pod.name}`);
            if (memChartEl && memChartEl._chart) {
                const newPercent = pod.mem_percent;
                const currentSeries = memChartEl._chart.w.config.series[0].data;
                const newData = [...currentSeries.slice(1), newPercent];
                memChartEl._chart.updateSeries([{ data: newData }]);
            }
        });

        // 4. Update Global Summary Stats
        const totalPods = pods.length;
        const healthyPods = pods.filter(p => p.status === 'Running').length;
        const alertPods = pods.filter(p => p.status !== 'Running').length;

        const totalEl = document.getElementById('summary-total-pods');
        if (totalEl) totalEl.textContent = totalPods;

        const healthyEl = document.getElementById('summary-healthy-pods');
        if (healthyEl) healthyEl.textContent = healthyPods;

        const alertsEl = document.getElementById('summary-alerts');
        const alertsContainer = document.getElementById('summary-alerts-container');
        if (alertsEl && alertsContainer) {
            alertsEl.textContent = alertPods;
            if (alertPods > 0) {
                alertsContainer.classList.add('active');
                alertsContainer.classList.remove('inactive');
                alertsEl.classList.add('stat-value-error');
            } else {
                alertsContainer.classList.remove('active');
                alertsContainer.classList.add('inactive');
                alertsEl.classList.remove('stat-value-error');
            }
        }

        // 5. Update Aggregate Charts
        pods.forEach(pod => {
            // Update CPU History
            if (!cpuHistory[pod.name]) cpuHistory[pod.name] = Array(MAX_HISTORY).fill(0);
            cpuHistory[pod.name].push(pod.cpu_percent);
            if (cpuHistory[pod.name].length > MAX_HISTORY) cpuHistory[pod.name].shift();

            // Update Memory History
            if (!memHistory[pod.name]) memHistory[pod.name] = Array(MAX_HISTORY).fill(0);
            memHistory[pod.name].push(pod.mem_percent);
            if (memHistory[pod.name].length > MAX_HISTORY) memHistory[pod.name].shift();
        });

        if (aggChartsInitialized) {
            let cpuSeries = [];
            let memSeries = [];

            if (currentChartMode === 'bar') {
                // Snapshot Mode: Just the latest value for each pod
                // Format: [{ data: [{x: 'pod-name', y: val}, ...] }]
                const cpuData = pods.map(p => ({ x: p.name, y: p.cpu_percent }));
                const memData = pods.map(p => ({ x: p.name, y: p.mem_percent }));

                // Bar chart usually expects a single series with categories, OR, multiple series if grouped.
                // "Grouped Bar" user request => Side-by-side comparison.
                // Actually, if we want to compare Pods, a simple Bar Chart where X=PodName, Y=Value is easiest.
                // But if we want consistent color mapping per pod...
                // Option A: 1 Series, X=PodName. Color by category (distrubuted).
                // Option B: N Series (1 per pod), each with 1 data point.

                // Let's use Option A (Single Series) for "Snapshot" as it's cleaner for "Pod A vs Pod B".
                // But we need to maintain colors. ApexCharts `distributed: true` handles this.

                cpuSeries = [{ name: 'CPU Usage', data: cpuData }];
                memSeries = [{ name: 'Memory', data: memData }];

                // We need to ensure distributed is set for Bar mode
                // This might need updateOptions call if not set initially.
                // Let's handle this in render logic or assume default colors work well enough.

            } else {
                // Timeline Mode (Stacked or Line)
                cpuSeries = Object.keys(cpuHistory).map(name => ({
                    name: name,
                    data: cpuHistory[name]
                }));

                memSeries = Object.keys(memHistory).map(name => ({
                    name: name,
                    data: memHistory[name]
                }));
            }

            if (aggCpuChart) {
                // For Bar chart, we might need to enable `plotOptions.bar.distributed = true` for colorful bars
                if (currentChartMode === 'bar') {
                    aggCpuChart.updateOptions({
                        plotOptions: { bar: { distributed: true, horizontal: false } },
                        xaxis: { type: 'category' } // Ensure Category axis
                    }, false, false); // Prevent full redraw flicker if possible
                } else {
                    // Reset for time series
                    aggCpuChart.updateOptions({
                        plotOptions: { bar: { distributed: false } },
                        xaxis: { type: 'numeric' }
                    }, false, false);
                }
                aggCpuChart.updateSeries(cpuSeries);
            }

            if (aggMemChart) {
                if (currentChartMode === 'bar') {
                    aggMemChart.updateOptions({
                        plotOptions: { bar: { distributed: true, horizontal: false } },
                        xaxis: { type: 'category' }
                    }, false, false);
                } else {
                    aggMemChart.updateOptions({
                        plotOptions: { bar: { distributed: false } },
                        xaxis: { type: 'numeric' }
                    }, false, false);
                }
                aggMemChart.updateSeries(memSeries);
            }
        }
    }

    function startPolling() {
        setInterval(() => {
            fetch('/api/stats/')
                .then(response => response.json())
                .then(data => {
                    if (data.pods) {
                        updateDashboard(data.pods);
                    }
                })
                .catch(err => console.error('Polling error:', err));
        }, 2000); // Poll every 2 seconds
    }

    // Start polling after initial render
    // Start polling after initial render
    startPolling();

    // --- Dynamic Theme Switching for Charts (MutationObserver) ---
    // Watch for changes to the data-theme attribute on the html element
    const themeObserver = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
            if (mutation.type === 'attributes' && mutation.attributeName === 'data-theme') {
                const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
                const newTheme = isDark ? 'dark' : 'light';

                const updateOpts = {
                    theme: { mode: newTheme },
                    grid: { borderColor: isDark ? '#334155' : '#e2e8f0' },
                    yaxis: { labels: { style: { colors: isDark ? '#94a3b8' : '#64748b' } } }
                };

                if (aggChartsInitialized) {
                    if (aggCpuChart) aggCpuChart.updateOptions(updateOpts);
                    if (aggMemChart) aggMemChart.updateOptions(updateOpts);
                }
            }
        });
    });

    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    // --- Chart Modal Logic ---
    let modalChart = null;
    const modalBackdrop = document.getElementById('chart-modal');

    window.openChartModal = function (type) {
        if (!modalBackdrop) return;

        // 1. Show Modal
        modalBackdrop.classList.remove('hidden');
        // Force reflow
        void modalBackdrop.offsetWidth;
        modalBackdrop.classList.add('active');

        // 2. Determine Source Data
        let sourceChart = (type === 'cpu') ? aggCpuChart : aggMemChart;
        let title = (type === 'cpu') ? 'CPU Usage Detail' : 'Memory Allocation Detail';
        document.getElementById('modal-chart-title').textContent = title;

        if (!sourceChart) return;

        // 3. Clone Config
        // We get the current options and series from the active chart
        // Note: ApexCharts internal structure is complex, best to reconstruct valid config
        // or strictly copy the data we manage (cpuHistory/memHistory)

        const isDark = document.documentElement.getAttribute('data-theme') === 'dark';

        const modalOptions = {
            chart: {
                type: sourceChart.w.config.chart.type || 'area',
                height: '100%',
                stacked: sourceChart.w.config.chart.stacked,
                animations: { enabled: false }, // No animation for instant open
                toolbar: { show: true, tools: { download: true, selection: true, zoom: true, zoomin: true, zoomout: true, pan: true, reset: true } }
            },
            colors: sourceChart.w.config.colors,
            series: sourceChart.w.config.series, // Use current series snapshot
            stroke: sourceChart.w.config.stroke,
            fill: sourceChart.w.config.fill,
            dataLabels: { enabled: false },
            grid: {
                borderColor: isDark ? '#334155' : '#e2e8f0',
            },
            xaxis: {
                type: 'numeric', // or category depending on mode
                labels: { show: true, style: { colors: isDark ? '#94a3b8' : '#64748b' } },
                tooltip: { enabled: true }
            },
            yaxis: {
                labels: { style: { colors: isDark ? '#94a3b8' : '#64748b' } }
            },
            theme: { mode: isDark ? 'dark' : 'light' },
            legend: { position: 'top' }
        };

        // Bar mode specific tweaks
        if (currentChartMode === 'bar') {
            modalOptions.plotOptions = { bar: { distributed: true } };
            modalOptions.xaxis.type = 'category';
        }

        // 4. Render
        const container = document.getElementById('modal-chart-container');
        if (modalChart) modalChart.destroy();
        container.innerHTML = ''; // connect

        modalChart = new ApexCharts(container, modalOptions);
        modalChart.render();
    };

    window.closeChartModal = function () {
        if (!modalBackdrop) return;
        modalBackdrop.classList.remove('active');
        setTimeout(() => {
            modalBackdrop.classList.add('hidden');
            if (modalChart) {
                modalChart.destroy();
                modalChart = null;
            }
        }, 300); // Match transition duration
    };

    // Close on backdrop click
    modalBackdrop.addEventListener('click', (e) => {
        if (e.target === modalBackdrop) window.closeChartModal();
    });
});
