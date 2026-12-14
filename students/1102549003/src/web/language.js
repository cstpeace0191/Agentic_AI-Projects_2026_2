"use strict";

function preferredLanguage() {
    const explicit = new URL(location.href).searchParams.get("lang");
    const valid = explicit === "en" || explicit === "ko";
    try {
        if (valid) localStorage.setItem("ticklab.language", explicit);
        return valid ? explicit : localStorage.getItem("ticklab.language") === "en" ? "en" : "ko";
    } catch {
        return valid ? explicit : "ko";
    }
}

const uiLanguage = preferredLanguage();
const uiLocale = uiLanguage === "en" ? "en-US" : "ko-KR";
function uiText(korean, english) {
    return uiLanguage === "en" ? english : korean;
}

document.documentElement.lang = uiLanguage;
if (uiLanguage === "en") {
    // Translate only annotated, app-owned text. Icons, stock symbols and user input stay intact.
    for (const el of document.querySelectorAll("[data-en]")) {
        const label = Array.from(el.childNodes).find(n => n.nodeType === Node.TEXT_NODE && n.nodeValue.trim());
        if (label) label.nodeValue = label.nodeValue.replace(label.nodeValue.trim(), () => el.dataset.en);
    }
    for (const el of document.querySelectorAll("[data-en-aria]")) el.setAttribute("aria-label", el.dataset.enAria);
    for (const el of document.querySelectorAll("[data-en-placeholder]")) el.placeholder = el.dataset.enPlaceholder;
}

for (const choice of document.querySelectorAll('#ui-language input[type="radio"]')) {
    choice.checked = choice.value === uiLanguage;
    choice.addEventListener("change", () => {
        if (!choice.checked || choice.value === uiLanguage) return;
        const url = new URL(location.href);
        url.searchParams.set("lang", choice.value);
        history.replaceState(history.state, "", url);
        location.reload();
    });
}
