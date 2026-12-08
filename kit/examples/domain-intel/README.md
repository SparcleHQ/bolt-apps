# Domain Intel

Live parallel domain inspection across Google DNS-over-HTTPS, RDAP, and crt.sh Certificate Transparency logs.

**Run these commands** from the repo root:
```
./bolt-apps lint kit/examples/domain-intel --personal
./bolt-apps check kit/examples/domain-intel
./bolt-apps pack kit/examples/domain-intel --personal --version 1.2.0 --out ../domain-intel-1.2.0.boltpack
./bolt-apps verify ../domain-intel-1.2.0.boltpack
```
