# chomikbox-nix

Natywny klient **ChomikBoxa (chomikuj.pl)** na Linuxa, pakowany
Niksem jako flake. Czysty Python (tylko stdlib), bez Wine
i bez emulatorów.

W nixpkgs nie ma ani `chomikbox`, ani `chomik` (sprawdzone
`nix search` 2026-12-25), więc to jest port od zera.

## Uczciwie o API

chomikuj.pl **nie publikuje oficjalnego API dla programistów**.
Klient rozmawia protokołem SOAP oficjalnej aplikacji ChomikBox
(`box.chomikuj.pl/services/ChomikBoxService.svc`, akcje `Auth`,
`Folders`, `Download`, `UploadToken`) — tym samym, którego używa
oryginalny ChomikBox. Protokół może się zmienić bez zapowiedzi,
a serwis może naliczać transfer zgodnie z Twoim kontem.
Klient działa tylko na Twoim koncie i nie obchodzi żadnych
zabezpieczeń ani limitów.

Jeśli serwis zacznie wymagać klucza aplikacji, podaj go przez
zmienną `CHOMIKUJ_API_KEY` — klient dołączy go do logowania.
Wersję klienta zmienisz przez `CHOMIKUJ_CLIENT_VERSION`.

## Użycie

```sh
nix run . -- --help
export CHOMIKUJ_LOGIN=twoj_login
# hasło poda prompt (albo CHOMIKUJ_PASSWORD, ale prompt bezpieczniejszy)
nix run . -- login-test
nix run . -- ls /
nix run . -- ls /prywatne/
nix run . -- upload ./plik.zip
nix run . -- upload ./plik.zip --folder-id 12345
nix run . -- download <id-pliku-z-ls> -o ./plik.zip
```

Danych logowania nigdzie nie zapisujemy; hasło idzie do serwera
jako hash MD5, tak jak w oryginalnym ChomikBoxie, po HTTPS.

## NixOS

```nix
{
  inputs.chomikbox.url = "github:<twoj-login>/chomikbox-nix";
  imports = [ inputs.chomikbox.nixosModules.default ];
  programs.chomikbox.enable = true;
}
```

## Build

```sh
nix build .#chomikbox
./result/bin/chomikbox --help
```

## Licencja

MIT (klient). Chomikuj.pl i ChomikBox to znaki ich właściciela;
projekt nie jest z nimi powiązany.
