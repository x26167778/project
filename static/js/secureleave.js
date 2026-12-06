
/* ==========================================
   SECURELEAVE APPLICATION JAVASCRIPT
   ========================================== */

"use strict";

document.addEventListener("DOMContentLoaded", function () {

    const sidebar = document.getElementById("appSidebar");

    const sidebarToggle = document.getElementById(
        "sidebarToggle"
    );

    const sidebarOverlay = document.getElementById(
        "sidebarOverlay"
    );


    /* ======================================
       RESPONSIVE SIDEBAR
       ====================================== */

    function openSidebar() {

        if (!sidebar || !sidebarOverlay || !sidebarToggle) {
            return;
        }

        sidebar.classList.add("show");

        sidebarOverlay.classList.add("show");

        document.body.classList.add("sidebar-open");

        sidebarToggle.setAttribute(
            "aria-expanded",
            "true"
        );

        const firstLink = sidebar.querySelector("a");

        if (firstLink) {
            firstLink.focus();
        }

    }


    function closeSidebar(restoreFocus = false) {

        if (!sidebar || !sidebarOverlay || !sidebarToggle) {
            return;
        }

        sidebar.classList.remove("show");

        sidebarOverlay.classList.remove("show");

        document.body.classList.remove("sidebar-open");

        sidebarToggle.setAttribute(
            "aria-expanded",
            "false"
        );

        if (restoreFocus) {
            sidebarToggle.focus();
        }

    }


    if (sidebarToggle && sidebar) {

        sidebarToggle.addEventListener(
            "click",
            function () {

                if (sidebar.classList.contains("show")) {

                    closeSidebar(true);

                } else {

                    openSidebar();

                }

            }
        );

    }


    if (sidebarOverlay) {

        sidebarOverlay.addEventListener(
            "click",
            function () {
                closeSidebar(true);
            }
        );

    }


    /* Close sidebar using Escape */

    document.addEventListener(
        "keydown",
        function (event) {

            if (
                event.key === "Escape" &&
                sidebar &&
                sidebar.classList.contains("show")
            ) {

                closeSidebar(true);

            }

        }
    );


    /* Reset sidebar when switching to desktop */

    window.addEventListener(
        "resize",
        function () {

            if (window.innerWidth >= 992) {

                closeSidebar();

            }

        }
    );


    /* Close sidebar when navigation is selected */

    if (sidebar) {

        const navigationLinks = sidebar.querySelectorAll(
            "a.sidebar-link"
        );

        navigationLinks.forEach(function (link) {

            link.addEventListener(
                "click",
                function () {

                    if (window.innerWidth < 992) {

                        closeSidebar();

                    }

                }
            );

        });

    }

});
