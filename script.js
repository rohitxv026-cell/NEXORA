
/* ===================================
   NEXORA - WEBSITE JAVASCRIPT
   Currency Detection + Order System
=================================== */

// CURRENCY SETTINGS
const currencyMap = {
    BD: "BDT",
    US: "USD",
    GB: "GBP",
    IN: "INR",
    PK: "PKR",
    SA: "SAR",
    AE: "AED",
    CA: "CAD",
    AU: "AUD",
    DE: "EUR",
    FR: "EUR",
    IT: "EUR",
    ES: "EUR",
    NL: "EUR",
    JP: "JPY",
    CN: "CNY",
    SG: "SGD",
    MY: "MYR",
    TR: "TRY",
    QA: "QAR",
    KW: "KWD",
    OM: "OMR",
    LK: "LKR",
    NP: "NPR",
    NG: "NGN",
    ZA: "ZAR"
};

const supportedCurrencies = [
    "BDT", "USD", "GBP", "EUR", "INR", "PKR",
    "SAR", "AED", "CAD", "AUD", "JPY", "CNY",
    "SGD", "MYR", "TRY", "QAR", "KWD", "OMR",
    "LKR", "NPR", "NGN", "ZAR"
];

let currentCurrency = "BDT";
let exchangeRates = { BDT: 1 };

const currencySelect = document.getElementById("currencySelect");

// FORMAT PRICE
function formatPrice(amount, currency) {
    try {
        return new Intl.NumberFormat("en", {
            style: "currency",
            currency: currency,
            maximumFractionDigits: 2
        }).format(amount);
    } catch (error) {
        return amount.toFixed(2) + " " + currency;
    }
}

// UPDATE WEBSITE PRICES
function updatePrices() {
    const priceElements = document.querySelectorAll("[data-price-bdt]");

    priceElements.forEach(element => {
        const basePrice = Number(element.dataset.priceBdt);

        if (!Number.isFinite(basePrice)) return;

        const rate = exchangeRates[currentCurrency] || 1;
        const convertedPrice = basePrice * rate;

        element.textContent = formatPrice(
            convertedPrice,
            currentCurrency
        );
    });
}

// CHANGE CURRENCY
function changeCurrency(currency) {
    if (!supportedCurrencies.includes(currency)) return;

    currentCurrency = currency;
    updatePrices();

    if (currencySelect) {
        currencySelect.value = currency;
    }

    try {
        localStorage.setItem("nexora_currency", currency);
    } catch (error) {
        console.log("Currency preference could not be saved.");
    }
}

// LOAD EXCHANGE RATES
async function loadExchangeRates() {
    try {
        const response = await fetch(
            "https://open.er-api.com/v6/latest/BDT"
        );

        if (!response.ok) {
            throw new Error("Exchange rate service unavailable.");
        }

        const data = await response.json();

        if (data.result === "success" && data.rates) {
            exchangeRates = data.rates;
            exchangeRates.BDT = 1;
            updatePrices();
        }
    } catch (error) {
        console.error("Currency rate error:", error);
    }
}

// DETECT VISITOR COUNTRY
async function detectVisitorCurrency() {
    let detectedCurrency = "BDT";

    try {
        const response = await fetch("https://ipapi.co/json/");

        if (!response.ok) {
            throw new Error("Country detection failed.");
        }

        const data = await response.json();

        if (data.country_code && currencyMap[data.country_code]) {
            detectedCurrency = currencyMap[data.country_code];
        }
    } catch (error) {
        console.log("Using default currency: BDT");
    }

    let savedCurrency = null;

    try {
        savedCurrency = localStorage.getItem("nexora_currency");
    } catch (error) {
        console.log("Saved currency unavailable.");
    }

    const finalCurrency =
        savedCurrency && supportedCurrencies.includes(savedCurrency)
            ? savedCurrency
            : detectedCurrency;

    changeCurrency(finalCurrency);
}

// SETUP CURRENCY SELECTOR
function setupCurrencySelector() {
    if (!currencySelect) return;

    currencySelect.innerHTML = "";

    supportedCurrencies.forEach(currency => {
        const option = document.createElement("option");
        option.value = currency;
        option.textContent = currency;
        currencySelect.appendChild(option);
    });

    currencySelect.addEventListener("change", () => {
        changeCurrency(currencySelect.value);
    });
}

// START CURRENCY SYSTEM
setupCurrencySelector();
loadExchangeRates();
detectVisitorCurrency();


// ===================================
// MOBILE NAVIGATION
// ===================================

const menuBtn = document.getElementById("menuBtn");
const navLinks = document.getElementById("navLinks");

if (menuBtn && navLinks) {
    menuBtn.addEventListener("click", () => {
        const isOpen = navLinks.classList.toggle("active");

        menuBtn.setAttribute("aria-expanded", String(isOpen));
        menuBtn.textContent = isOpen ? "✕" : "☰";
    });

    navLinks.querySelectorAll("a").forEach(link => {
        link.addEventListener("click", () => {
            navLinks.classList.remove("active");
            menuBtn.setAttribute("aria-expanded", "false");
            menuBtn.textContent = "☰";
        });
    });
}


// ===================================
// PACKAGE BUTTONS
// ===================================

const packageButtons = document.querySelectorAll(".order-btn");
const packageSelect = document.getElementById("customerPackage");

packageButtons.forEach(button => {
    button.addEventListener("click", () => {
        if (packageSelect) {
            packageSelect.value = button.dataset.package || "";
        }
    });
});


// ===================================
// ORDER FORM
// ===================================

const contactForm = document.getElementById("contactForm");
const submitButton = document.getElementById("submitOrder");
const formNote = document.getElementById("formNote");

if (contactForm) {
    contactForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const name = document.getElementById("customerName").value.trim();
        const email = document.getElementById("customerEmail").value.trim();
        const packageName = document.getElementById("customerPackage").value;
        const message = document.getElementById("customerMessage").value.trim();

        if (!name || !email || !packageName || !message) {
            alert("Please fill in all fields.");
            return;
        }

        const order = {
            name: name,
            email: email,
            package: packageName,
            message: message,
            currency: currentCurrency
        };

        const whatsappWindow = window.open("about:blank", "_blank");

        if (submitButton) {
            submitButton.disabled = true;
            submitButton.textContent = "Sending Order...";
        }

        if (formNote) {
            formNote.textContent = "Please wait. Saving your order...";
        }

        try {
            const response = await fetch("/api/orders", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(order)
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Could not save your order.");
            }

            const whatsappMessage =
                "Hello NEXORA! I want to order a website.\n\n" +
                "Name: " + name + "\n" +
                "Email: " + email + "\n" +
                "Package: " + packageName + "\n" +
                "Project Details: " + message;

            const whatsappURL =
                "https://wa.me/8801329048181?text=" +
                encodeURIComponent(whatsappMessage);

            if (whatsappWindow) {
                whatsappWindow.location.href = whatsappURL;
            } else {
                window.location.href = whatsappURL;
            }

            if (formNote) {
                formNote.textContent =
                    "Order saved successfully. WhatsApp is opening...";
            }

            contactForm.reset();

        } catch (error) {
            if (whatsappWindow) {
                whatsappWindow.close();
            }

            console.error("Order error:", error);

            alert(
                "Order could not be saved: " +
                error.message +
                "\nPlease check that the Flask server is running."
            );

            if (formNote) {
                formNote.textContent = "Something went wrong. Please try again.";
            }

        } finally {
            if (submitButton) {
                submitButton.disabled = false;
                submitButton.textContent = "Send Order via WhatsApp ↗";
            }
        }
    });
}


// ===================================
// FOOTER YEAR
// ===================================

const copyright = document.querySelector(".copyright");

if (copyright) {
    copyright.textContent =
        "© " + new Date().getFullYear() +
        " NEXORA. All Rights Reserved.";
}


// ===================================
// SCROLL REVEAL ANIMATION
// ===================================

const revealElements = document.querySelectorAll(
    ".service-card, .project-card, .price-card, .contact-details, .contact-form"
);

if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add("visible");
                observer.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.12
    });

    revealElements.forEach(element => {
        element.classList.add("reveal");
        observer.observe(element);
    });
}
