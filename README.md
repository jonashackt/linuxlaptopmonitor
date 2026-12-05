# Monitor for Linux & Local AI Hardware

Collects news about two kinds of hardware and shows it on a web page:

- **Laptops:** professional Linux-capable laptops as an alternative to the Mac, for example ThinkPads, Framework, HP ZBook/EliteBook and Dell Pro.
- **AI Workstations:** mini PCs, workstations and multi-GPU systems for local AI, such as machines with AMD Ryzen AI Max (Strix Halo, Gorgon Halo) or NVIDIA DGX Spark.

Technologies like ROCm, CUDA, unified memory and llama.cpp are tags and filters, so they show up under both.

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

If it shows up on your phone, you're set. When the monitor finds new related posts, it should notify you like this:

![](docs/ntfy.sh-android.jpg)

## Changing the watchlist

The models that trigger notifications are listed in [`config/watchlist.yaml`](config/watchlist.yaml). You can edit the file directly on GitHub, including from your phone. After you save, the check runs automatically and fails on typos.

An entry can be limited to a device class (`class: laptop` or `class: workstation`), so that for example a laptop entry does not fire for desktop news. The comments at the top of the file explain every field.

## Development

Architecture, configuration, commands and rules for coding agents are in [`AGENTS.md`](AGENTS.md).
