# Advertising (Google AdSense)

Host: getmcpindex.com. Publisher: ca-pub-6925791999163076 (ads.txt, and the google-adsense-account meta tag on every page).

Built Dec 16, 2026 like percentease, calcmycompound and keyspoken (ads.py, advertising.js, the .ad rules in style.css):

- Slots render only when the build sees NEXT_PUBLIC_ADS_ENABLED, NEXT_PUBLIC_ADS_APPROVED and NEXT_PUBLIC_ADS_CONSENT_READY all set to "true". They are GitHub Actions repository variables, passed to the build step in update.yml and reviewed-refresh.yml. Unset means off: no slot markup, no loader, no ad request.
- Placement: home banner after the hero and a slot before the footer; an in-feed slot after every 12 rows of long newest-first lists (category, remote, catalog pages 2+, the no-key guide list), never in a ranking, search result or install list; server pages get one slot below the facts grid (after the install area, never beside install or copy buttons) and one at the end; every other page gets one at the end.
- Each slot is a labelled box of fixed size (300x250, or 300x100 / 728x90 banners) holding a house card under the unit, so fill, no-fill and blocked states never move the page.
- advertising.js loads the SDK on the first tap, key press, touch or scroll (or 6 s after load), with personalisation off, and requests each unit once, near the viewport, only on getmcpindex.com and only on URLs with no query or fragment, so search text never reaches an ad request. Google's CMP handles consent; the footer "Advertising privacy choices" button opens it once it is ready.
- The privacy, advertising disclosure and /ai pages describe the live or not-live state from the same flags.

To turn ads on after AdSense approves the site: set the three repository variables to "true" (the unit is 6939405217, set in ads.py) and let the next build ship. Confirm the CMP message for EEA/UK and US states is published for this site first.
