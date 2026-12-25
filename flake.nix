{
  description = "ChomikBox (chomikuj.pl) native Linux client, packaged with Nix";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.05";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      chomikbox = pkgs.stdenv.mkDerivation {
        pname = "chomikbox";
        version = "0.1.0";
        src = ./.;
        nativeBuildInputs = [ pkgs.makeWrapper ];
        dontBuild = true;
        installPhase = ''
          runHook preInstall
          mkdir -p $out/bin $out/share/applications
          install -m 755 chomikbox.py $out/bin/chomikbox
          wrapProgram $out/bin/chomikbox \
            --prefix PATH : ${pkgs.lib.makeBinPath [ pkgs.python3 ]}
          cat > $out/share/applications/chomikbox.desktop <<'EOF'
          [Desktop Entry]
          Type=Application
          Name=ChomikBox
          Comment=Klient chomikuj.pl (Nix)
          Exec=chomikbox ls
          Categories=Network;FileTransfer;
          Terminal=true
          EOF
          runHook postInstall
        '';
        meta = with pkgs.lib; {
          description = "Native Linux client for chomikuj.pl (ChomikBox protocol)";
          homepage = "https://chomikuj.pl";
          license = licenses.mit;
          platforms = [ "x86_64-linux" ];
          mainProgram = "chomikbox";
        };
      };
    in
    {
      packages.${system} = {
        inherit chomikbox;
        default = chomikbox;
      };
      apps.${system}.default = {
        type = "app";
        program = "${chomikbox}/bin/chomikbox";
      };
      nixosModules.default = { config, lib, ... }: {
        options.programs.chomikbox.enable =
          lib.mkEnableOption "ChomikBox client";
        config = lib.mkIf config.programs.chomikbox.enable {
          environment.systemPackages = [ chomikbox ];
        };
      };
      devShells.${system}.default = pkgs.mkShell {
        packages = [ chomikbox pkgs.python3 ];
      };
    };
}
