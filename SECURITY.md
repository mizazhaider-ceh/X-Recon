# Security

## Report a problem

Please do not open a public issue for a security problem in X-Recon. Send
[a private report on GitHub](https://github.com/mizazhaider-ceh/X-Recon/security/advisories/new)
instead. Say which version you use and how to repeat the problem.

## Supported versions

Only the newest version gets security fixes. If you use version 3.0, update before you open the web dashboard again.

## How the dashboard is protected

The dashboard can start scans and holds results about other people's systems, so only its owner may use it:

- It listens on `127.0.0.1` only. There is no option to open it to a network.
- It opens through a link from the terminal that works once.
- It refuses requests that come from other websites, or that use another host name.
- Reports are shown without scripts, and every value in them is escaped.
- API keys stay in `.env`. The page only learns whether a key is set.

What it does not protect against: other programs that run under your own user account can read your files, and so your reports and keys.
