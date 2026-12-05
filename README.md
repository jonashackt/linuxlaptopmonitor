# Laptop Monitor

Collects news about professional Linux laptops (e.g. machines with fingerprint readers, ThinkPads, Framework laptops, HP Elitebooks etc. featuring hardware for local AI) - and shows it on a web page.

Site: https://jonashackt.github.io/linuxlaptopmonitor/
RSS feed: https://jonashackt.github.io/linuxlaptopmonitor/rss.xml

## Push notifications on your phone

When a new article matches an entry on the watchlist, you get a push message through [ntfy.sh](https://ntfy.sh). You don't need an account.

1. Ask Jonas for the topic name. It is deliberately not public.
2. Install the ntfy app for [Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy) or [iOS](https://apps.apple.com/app/ntfy/id1625396347). On a desktop you can also use https://ntfy.sh/app in the browser.
3. In the app, tap "+" ("Subscribe to topic"), enter the topic name and leave the server set to `ntfy.sh`.
4. Allow notifications when Android or iOS asks.

To test, Jonas or you can send a message:

```
curl -d "Test" ntfy.sh/TOPIC-NAME
```

If it shows up on your phone, you're set.

## Changing the watchlist

The models that trigger notifications are listed in [`config/watchlist.yaml`](config/watchlist.yaml). You can edit the file directly on GitHub, including from your phone. After you save, the check runs automatically and fails on typos.

## Development

Architecture, commands and rules for coding agents are in [`AGENTS.md`](AGENTS.md).
