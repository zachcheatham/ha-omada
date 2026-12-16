## Marketplace compatibility

The built-in [Marketplace](https://www.home-assistant.io/integrations/marketplace/)
replaces HACS starting with HA 2026.11. Existing HACS installations and custom
repositories migrate automatically; do not remove/reinstall the integration
just to change stores. Updates to already-loaded Python integrations still
require a Home Assistant restart. First-time config-flow installs can be set
up immediately on Marketplace; restart if Home Assistant requests it.

This repository is installed by URL as a **custom repository**, not a claim of
acceptance into the default catalog. Keep `hacs.json`: Marketplace uses the
same metadata and catalog. The `hacs/action` validation name is also unchanged.
No release-ZIP mode is enabled without matching published release assets.

Publishing references:
- [Integration publishing](https://contributors.home-assistant.io/marketplace/guides/integrations/)
- [Metadata](https://contributors.home-assistant.io/marketplace/reference/hacs-json/)
- [Validation](https://contributors.home-assistant.io/marketplace/reference/validation/)


Brand icon source: [Home Assistant brands, omada](https://github.com/home-assistant/brands/tree/master/custom_integrations/omada).

### Default-catalog publication blocker

Neither this fork nor its upstream currently declares a license. Catalog
validation fails until upstream permissions are clarified; do not add a new
license to upstream code without authorization. URL-based installation is separate
from default-catalog acceptance.
