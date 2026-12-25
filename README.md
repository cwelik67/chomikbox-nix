# chomikbox-nix

**Native ChomikBox (chomikuj.pl) client for Linux, packaged with Nix
as a flake.** Pure Python (standard library only), no Wine, no
emulators.

Neither `chomikbox` nor `chomik` exists in nixpkgs (checked with
`nix search` on 2026-12-25), so this is a from-scratch port.

> **Honest note about the API:** chomikuj.pl does not publish an
> official developer API. This client speaks the SOAP protocol of the
> official ChomikBox application
> (`box.chomikuj.pl/services/ChomikBoxService.svc`, actions `Auth`,
> `Folders`, `Download`, `UploadToken`) — the same protocol the
> original ChomikBox uses. The protocol may change without notice,
> and the service may charge transfer according to your account. The
> client only ever acts on your own account and does not bypass any
> security measures or limits.

## Installation

Run it directly without installing:

```sh
nix run github:cwelik67/chomikbox-nix -- --help
```

Or add it to your Nix profile:

```sh
nix profile install github:cwelik67/chomikbox-nix
```

### NixOS

```nix
{
  inputs.chomikbox.url = "github:cwelik67/chomikbox-nix";
  imports = [ inputs.chomikbox.nixosModules.default ];
  programs.chomikbox.enable = true;
}
```

### Build from source

```sh
nix build .#chomikbox
./result/bin/chomikbox --help
```

## Usage

```sh
export CHOMIKUJ_LOGIN=your_login
# the password is asked via a prompt (CHOMIKUJ_PASSWORD also works,
# but the prompt is safer)
chomikbox login-test
chomikbox ls /
chomikbox ls /private/
chomikbox upload ./file.zip
chomikbox upload ./file.zip --folder-id 12345
chomikbox download <file-id-from-ls> -o ./file.zip
```

Credentials are never stored anywhere; the password is sent to the
server as an MD5 hash over HTTPS, exactly like the original
ChomikBox.

If the service ever starts requiring an application key, provide it
via the `CHOMIKUJ_API_KEY` environment variable and the client will
include it in the login request. The reported client version can be
overridden with `CHOMIKUJ_CLIENT_VERSION`.

## License

MIT (the client). Chomikuj.pl and ChomikBox are trademarks of their
respective owner; this project is not affiliated with them.
