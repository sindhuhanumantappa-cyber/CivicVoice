let currentLanguage = "en";
function toggleLanguage() {
  currentLanguage = currentLanguage === "en" ? "kn" : "en";
  document.querySelectorAll("[data-en][data-kn]").forEach((element) => {
    element.textContent = element.dataset[currentLanguage];
  });
}
