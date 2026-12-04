# CONTINUUM storytelling website

This directory is reserved for the separate public storytelling website. It is developed independently of the application.

## Rules

* The application never depends on this directory, and this directory never imports application code.
* The website reads only published, verified material: `evidence.json` at the repository root, and the guest URL that `scripts/set_guest_url.py` writes to `guest_site_config.json` on the presenter's computer (that file is not committed, because the tunnel address changes on every start).
* Every figure on the website must come from `evidence.json` with its source. Measured, mock tested and modelled results stay visibly separate.
* No private application data, keys or real patient information.
* Contributions to this directory go through pull requests like the rest of the repository.
