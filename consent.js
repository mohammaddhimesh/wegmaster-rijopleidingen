/* WegMaster — tracking-instellingen (laden vóór Google Tag Manager)
   - Google Ads / GA4 / Clarity draaien via GTM (GTM-P3T8JRZK); consent standaard 'granted', geen cookiebanner.
   - Eigenaar-schakelaar: open 1x  /?owner=1  op je eigen telefoon/pc
     -> Clarity laadt daar niet, GA4 telt je niet mee en er gaan GEEN Google Ads-conversies weg.
     Ongedaan maken: /?owner=0
   - Testmodus: /?wmtest=1  (alleen dit tabblad/deze sessie)
     -> alle events lopen door GTM (zichtbaar in Tag Assistant), maar er gaan GEEN Google Ads-conversies weg
        en GA4 krijgt ze als debug (DebugView). Uitzetten: /?wmtest=0 of tabblad sluiten.        */
(function () {
  var OWNER_KEY = 'wm_owner';
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { dataLayer.push(arguments); };

  function read(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function write(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function del(k) { try { localStorage.removeItem(k); } catch (e) {} }

  // Oude keuze uit de vroegere cookiebanner opruimen (anders blijft 'denied' hangen)
  del('wm_consent');

  // ---- Eigenaar-schakelaar (?owner=1 / ?owner=0) ----
  try {
    var qs = new URLSearchParams(location.search);
    if (qs.get('owner') === '1') write(OWNER_KEY, '1');
    if (qs.get('owner') === '0') del(OWNER_KEY);
  } catch (e) {}
  var isOwner = read(OWNER_KEY) === '1';

  // ---- Testmodus (?wmtest=1 / ?wmtest=0), geldt per sessie ----
  var isTest = false;
  try {
    var qt = new URLSearchParams(location.search);
    if (qt.get('wmtest') === '1') sessionStorage.setItem('wm_test', '1');
    if (qt.get('wmtest') === '0') sessionStorage.removeItem('wm_test');
    isTest = sessionStorage.getItem('wm_test') === '1';
  } catch (e) {}

  // Eigenaar telt niet mee in Google Analytics 4
  if (isOwner) { window['ga-disable-G-RQ52QDSQX7'] = true; }

  // Voor GTM: eigenaar/test-vlag. GTM blokkeert dan de Google Ads-conversies (en Clarity voor de eigenaar).
  dataLayer.push({ wm_owner: isOwner ? 'true' : 'false', wm_test: isTest ? 'true' : 'false' });

  // ---- Google Consent Mode v2: alles toegestaan ----
  gtag('consent', 'default', {
    ad_storage: 'granted',
    ad_user_data: 'granted',
    ad_personalization: 'granted',
    analytics_storage: 'granted'
  });
  gtag('set', 'ads_data_redaction', false);
  gtag('set', 'url_passthrough', true);

  // ---- Herkomst onthouden: Meta-advertentie (utm_source=meta of fbclid) ----
  try {
    var q2 = new URLSearchParams(location.search);
    if (q2.get('utm_source') === 'meta' || q2.get('fbclid')) {
      write('wm_meta_ts', String(Date.now()));
      write('wm_meta_ad', q2.get('utm_content') || '');
    }
  } catch (e) {}
  // Bron voor e-mail en WhatsApp: de laatste advertentie-klik wint
  window.wmBron = function () {
    var mts = Number(read('wm_meta_ts') || 0), gts = Number(read('wm_gclid_ts') || 0);
    var hasG = !!read('wm_gclid');
    if (mts && mts >= gts) { var ad = read('wm_meta_ad'); return 'Meta advertentie' + (ad ? ' (' + ad + ')' : ''); }
    return hasG ? 'Google advertentie' : 'Website (geen advertentie)';
  };

  // ---- Meta Pixel (niet voor de eigenaar). Leeg ID = uit. ----
  var META_PIXEL_ID = '';
  window.wmMeta = function () {};
  if (META_PIXEL_ID && !isOwner) {
    var n = window.fbq = function () { n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments); };
    if (!window._fbq) window._fbq = n;
    n.push = n; n.loaded = true; n.version = '2.0'; n.queue = [];
    fbq('init', META_PIXEL_ID);
    fbq('track', 'PageView');
    window.wmMeta = function (ev, params) { try { fbq('track', ev, params || {}); } catch (e) {} };
    // Script pas laden na de pagina, zodat het de laadsnelheid niet raakt
    var loadFb = function () {
      var t = document.createElement('script'); t.async = true;
      t.src = 'https://connect.facebook.net/en_US/fbevents.js';
      document.head.appendChild(t);
    };
    if (document.readyState === 'complete') setTimeout(loadFb, 1500);
    else window.addEventListener('load', function () { setTimeout(loadFb, 1500); });
    // ViewContent: 1x per pagina zodra een pakketkaart in beeld komt
    var seen = false, tries = 0;
    var watchCards = function () {
      if (seen || !('IntersectionObserver' in window)) return;
      var cards = document.querySelectorAll('.auto-package-card, .pkg-card');
      if (cards.length) {
        var io = new IntersectionObserver(function (es) {
          es.forEach(function (x) { if (x.isIntersecting && !seen) { seen = true; window.wmMeta('ViewContent', { content_name: 'Lespakketten' }); io.disconnect(); } });
        }, { threshold: 0.5 });
        cards.forEach(function (c) { io.observe(c); });
      } else if (++tries < 10) { setTimeout(watchCards, 1500); }
    };
    window.addEventListener('load', watchCards);
  }

  // Microsoft Clarity (yxaoh4p5b0) laadt nu via GTM (niet voor de eigenaar).
})();
