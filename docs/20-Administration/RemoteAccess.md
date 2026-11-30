# Private remote access with Tailscale

Tailscale is an optional way for a caretaker and invited users to reach a Data Ark away from its local network. Local browsing and the hotspot work without it. Remote access needs power and internet at the Ark and the visiting device.

## Owner-controlled setup

Remote access is off until the owner deliberately installs and connects Tailscale using their own account. There is no shared DEJ Software tailnet, pre-authorized account, or automatic enrollment. This does not authorize DEJ Software to access the Ark. Tailscale is a separate service with its own terms, privacy practices and plan limits.

Prepared cards must not contain the builder's Tailscale identity or reusable enrollment keys. Recipient preparation refuses a nonempty `/var/lib/tailscale` directory; it does not erase credentials automatically. Retire the old node through the owner's Tailscale console before removing its state from an image intended for another owner. Private recovery backups may contain this state and must be protected as credentials.

## Caretaker controls

Open **System > System > Remote access...**, or select the small chain-link indicator beside the connection status. The dialog requires caretaker authorization. It shows the connection state, remote address and device-key expiry. The indicator is hidden when remote access is off, quiet when connected, and amber when enabled access needs attention; it does not expose addresses or account-enrollment links publicly.

**Install and connect Tailscale** (or **Connect Tailscale** when installed) asks for confirmation, then opens an owner-controlled sign-in link. On the supported Debian/Raspberry Pi OS Bookworm and Trixie hosts, an absent client is installed from Tailscale's signed official repository only after this action. Other hosts need their Linux administrator to install the official client first. Finish sign-in in your own browser and approve the named Data Ark.

**Disconnect** retains enrollment for reconnection. **Remove enrollment** signs the device out; reconnecting requires another sign-in. Both require confirmation and take effect after a short delay, allowing the browser to receive acknowledgment. Remote users then lose access, while local access remains. Close or lock caretaker access to clear the dialog's enrollment link.

Containers manage remote access on their host; these appliance controls are unavailable inside the Ark container. Initial Linux/Pi installation installs the fixed-scope control helper, not an enrolled Tailscale client. Existing installations can add the controls with `sudo python3 deploy/install_remote_access.py` after updating the software files; that installer does not start a connection or install the Tailscale package.

## Connect a Pi or Linux Ark

Keep local administrator access available during setup. Install the stable package for the host's actual distribution using [Tailscale's official Linux instructions](https://tailscale.com/docs/install/linux). The reference Debian 13 appliance uses the signed Debian Trixie repository. Installation needs internet; an offline Ark does not need Tailscale installed.

Connect using:

```sh
sudo tailscale up --accept-dns=false --accept-routes=false --advertise-exit-node=false --ssh=false --hostname=dataark
```

Open the authentication link on a trusted device, sign in to the owner's account, and connect the named Ark. Keep the enrollment link private. This setup does not advertise the home subnet or an exit node, enable Tailscale SSH, or replace appliance DNS. Preserve the existing hotspot and default route.

For Docker, manage Tailscale on the host. Do not give the Ark container privileged mode, host networking or a Docker socket just to add remote access.

## Use and limit access

Run `tailscale ip -4` on the Ark. Connect another authorized device to Tailscale and open `http://TAILSCALE-IP/`. Tailscale encrypts transport between its endpoints; that is separate from an HTTPS certificate. Tailnet membership is also separate from caretaker authorization.

Review access controls before inviting visitors. Share the Ark device rather than the entire home tailnet when only Ark access is needed. Restrict visitors to web/reader ports; do not assume a new node is limited to port 80. Keep administrator terminals, personal manuals and household data private unless explicitly shared. Tailscale Funnel/public exposure is not required.

Test the dashboard, an installed document, Kiwix, maps and downloads through the remote address. Readers on separate ports or links using LAN-only names may need a same-origin proxy or a carefully limited additional port. Test on an outside network, such as cellular data with Wi-Fi off. Performance depends on the home's upload speed.

## Maintenance and recovery

```sh
tailscale status
tailscale ip -4
systemctl is-enabled tailscaled
systemctl is-active tailscaled
```

Verify local web access, the hotspot, the default route and DNS after setup. Test a normal reconnection. The daemon starts on boot, but expired keys, revoked authorization, power loss or missing internet can prevent remote access. Review key expiry in the Tailscale console; do not silently disable it for an unattended appliance.

`sudo tailscale down` disconnects remote access while retaining the local Ark. To retire enrollment, use `sudo tailscale logout` and remove the node from the owner's console. Do not remove the only connection through which you can administer the appliance.

See [device sharing](https://tailscale.com/docs/features/sharing) and [access controls](https://tailscale.com/docs/features/services) for current settings.
