# Upstream synchronization

Merged upstream `zachcheatham/ha-omada` `dev` through `abf02ad`:

- Keep Omada 6 client commands on the private API; use OpenAPI for other client requests.
- Import ScannerEntity from the public device_tracker module.
- Use DeviceInfo.name rather than deprecated default_name for client devices.

The fork retains its force-provision button and Marketplace metadata/branding.
Offline regression checks execute isolated source functions with mocked request
methods; no controller/device commands are sent. Full HA lifecycle/live controller
testing is not claimed.

Run `python3 -m unittest discover -s tests -v` and
`python3 -m compileall -q custom_components`.

At synchronization time, [upstream PR #166](https://github.com/zachcheatham/ha-omada/pull/166)
was still open, unmerged, with no reviews or comments. Force provisioning is not
present upstream. The PR tracks this fork's dev branch, so pushing dev also updates
its contents; it is not a separate isolated feature branch.

The upstream licensing ambiguity remains unchanged; no license is added here.
