/**
 * Theme Management: The Celestial Toggle & Eclipse Transition
 */

const themeToggle = document.getElementById('theme-toggle');
const storageKey = 'theme-preference';

const getThemePreference = () => {
    if (localStorage.getItem(storageKey)) {
        return localStorage.getItem(storageKey);
    }
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
};

const setThemePreference = (theme) => {
    localStorage.setItem(storageKey, theme);
    document.documentElement.setAttribute('data-theme', theme);
};

// Apply initial theme immediately to prevent flash
const initialTheme = getThemePreference();
document.documentElement.setAttribute('data-theme', initialTheme);

themeToggle.addEventListener('click', (event) => {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    const nextTheme = currentTheme === 'light' ? 'dark' : 'light';

    // The Eclipse Transition (The Wow Factor)
    if (!document.startViewTransition) {
        // Fallback or legacy browsers logic could go here
        // For now, just swap
        setThemePreference(nextTheme);
        return;
    }

    // Get click position for the expansion origin
    const x = event.clientX;
    const y = event.clientY;
    const endRadius = Math.hypot(
        Math.max(x, innerWidth - x),
        Math.max(y, innerHeight - y)
    );

    const transition = document.startViewTransition(() => {
        setThemePreference(nextTheme);
    });

    transition.ready.then(() => {
        const clipPath = [
            `circle(0px at ${x}px ${y}px)`,
            `circle(${endRadius}px at ${x}px ${y}px)`,
        ];

        document.documentElement.animate(
            {
                clipPath: nextTheme === 'dark' ? clipPath : [...clipPath].reverse(),
            },
            {
                duration: 500,
                easing: 'cubic-bezier(0.4, 0, 0.2, 1)',
                pseudoElement: nextTheme === 'dark' 
                    ? '::view-transition-new(root)' 
                    : '::view-transition-old(root)',
            }
        );
    });
});
