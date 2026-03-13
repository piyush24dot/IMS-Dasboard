document.addEventListener('alpine:init', () => {
    Alpine.data('draggableGrid', () => ({
        sortable: null,
        locked: localStorage.getItem('gridLocked') === 'false' ? false : true, // Default to locked
        viewMode: localStorage.getItem('gridViewMode') || 'canvas', // canvas, report, diagnostic
        density: localStorage.getItem('gridDensity') || 'normal', // normal, compact
        searchQuery: '',

        matchService(text) {
            if (!this.searchQuery) return true;
            return text.toLowerCase().includes(this.searchQuery.toLowerCase());
        },

        setView(mode) {
            this.viewMode = mode;
            localStorage.setItem('gridViewMode', mode);
            // Re-init sortable if switching back to canvas
            if (mode === 'canvas') {
                this.$nextTick(() => {
                    if (this.sortable) this.sortable.option('disabled', this.locked);
                });
            }
        },

        toggleDensity() {
            this.density = this.density === 'normal' ? 'compact' : 'normal';
            localStorage.setItem('gridDensity', this.density);
        },

        init() {
            this.initSortable();
            this.$watch('locked', (val) => {
                localStorage.setItem('gridLocked', val);
                if (this.sortable) {
                    this.sortable.option('disabled', val);
                }
            });
        },

        initSortable() {
            const grid = this.$el.querySelector('.dashboard-grid');
            if (!grid) return;

            // Load saved order
            const savedOrder = JSON.parse(localStorage.getItem('gridOrder'));
            if (savedOrder) {
                const items = Array.from(grid.children);
                const itemsMap = new Map(items.map(i => [i.dataset.id, i]));

                // Clear grid and append in saved order
                items.forEach(i => i.remove());
                savedOrder.forEach(id => {
                    const item = itemsMap.get(id);
                    if (item) grid.appendChild(item);
                });
                // Append any new items not in saved order
                items.forEach(i => {
                    if (!savedOrder.includes(i.dataset.id)) grid.appendChild(i);
                });
            }

            this.sortable = new Sortable(grid, {
                animation: 150,
                handle: '.drag-handle', // Drag handle selector within list items
                disabled: this.locked,
                ghostClass: 'sortable-ghost',
                onEnd: () => {
                    this.saveOrder();
                }
            });
        },

        saveOrder() {
            const grid = this.$el.querySelector('.dashboard-grid');
            const order = Array.from(grid.children).map(item => item.dataset.id).filter(id => id);
            localStorage.setItem('gridOrder', JSON.stringify(order));
        },

        toggleLock() {
            this.locked = !this.locked;
        }
    }));
});
