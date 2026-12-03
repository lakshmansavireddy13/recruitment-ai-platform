document.addEventListener("DOMContentLoaded", function () {
    const shell = document.getElementById("tr-shell");
    const collapseBtn = document.getElementById("tr-collapse-btn");
    const mobileMenuBtn = document.getElementById("tr-mobile-menu-btn");
    const globalSearch = document.getElementById("tr-global-search");

    if (collapseBtn && shell) {
        collapseBtn.addEventListener("click", function () {
            shell.classList.toggle("sidebar-collapsed");
        });
    }

    if (mobileMenuBtn && shell) {
        mobileMenuBtn.addEventListener("click", function () {
            shell.classList.toggle("mobile-open");
        });
    }

    document.addEventListener("keydown", function (e) {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
            if (globalSearch) {
                e.preventDefault();
                globalSearch.focus();
                globalSearch.select();
            }
        }
    });
});
