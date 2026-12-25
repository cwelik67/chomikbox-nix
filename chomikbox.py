#!/usr/bin/env python3
"""Natywny klient ChomikBox (chomikuj.pl) dla Linuxa.

Rozmawia protokołem SOAP oficjalnej aplikacji ChomikBox
(https://box.chomikuj.pl/services/ChomikBoxService.svc).
chomikuj.pl nie publikuje oficjalnego API dla programistów, więc
protokół może się zmienić bez zapowiedzi. Klient działa wyłącznie
na koncie użytkownika: login i hasło podaje użytkownik przy
uruchomieniu (zmienne CHOMIKUJ_LOGIN / CHOMIKUJ_PASSWORD albo
interaktywny prompt). Nic nie jest wpisane na sztywno.
"""
import argparse
import getpass
import hashlib
import os
import sys
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

SERVICE = "https://box.chomikuj.pl/services/ChomikBoxService.svc"
CLIENT_VERSION = os.environ.get("CHOMIKUJ_CLIENT_VERSION", "2.0.8.2")
# Miejsce na klucz aplikacji, gdyby serwis zaczął go wymagać:
API_KEY = os.environ.get("CHOMIKUJ_API_KEY", "")


class ChomikError(Exception):
    pass


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _to_dict(elem):
    children = list(elem)
    if not children:
        return (elem.text or "").strip()
    out = {}
    for child in children:
        key = _local(child.tag)
        val = _to_dict(child)
        if key in out:
            if not isinstance(out[key], list):
                out[key] = [out[key]]
            out[key].append(val)
        else:
            out[key] = val
    return out


class ChomikBox:
    def __init__(self, login, password):
        self.login_name = login
        self._pass_hash = hashlib.md5(password.encode("utf-8")).hexdigest()
        self.token = ""
        self.hamster_id = 0

    def _action(self, action, inner_xml):
        body = (
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
            f"<s:Body><{action} xmlns=\"http://chomikuj.pl/\">"
            f"{inner_xml}</{action}></s:Body></s:Envelope>"
        ).encode("utf-8")
        req = urllib.request.Request(
            SERVICE,
            data=body,
            headers={
                "SOAPAction": f"http://chomikuj.pl/IChomikBoxService/{action}",
                "Content-Type": "text/xml;charset=utf-8",
                "User-Agent": "Mozilla/5.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                root = ET.fromstring(resp.read())
        except Exception as exc:
            raise ChomikError(f"{action}: błąd połączenia: {exc}") from exc
        result = None
        for elem in root.iter():
            if _local(elem.tag) == f"{action}Result":
                result = _to_dict(elem)
                break
        if result is None:
            raise ChomikError(f"{action}: nieoczekiwana odpowiedź serwera")
        status = result.get("status")
        if isinstance(status, dict):
            status = status.get("#text", "")
        if status and status != "Ok":
            msg = result.get("errorMessage", "")
            if isinstance(msg, dict):
                msg = msg.get("#text", "")
            raise ChomikError(f"{action}: {msg or status}")
        return result

    def login(self):
        extra = f"<apiKey>{escape(API_KEY)}</apiKey>" if API_KEY else ""
        resp = self._action(
            "Auth",
            f"<name>{escape(self.login_name)}</name>"
            f"<passHash>{self._pass_hash}</passHash>"
            f"<client><name>chomikbox</name>"
            f"<version>{escape(CLIENT_VERSION)}</version></client>"
            f"<ver>4</ver>{extra}",
        )
        self.hamster_id = int(resp.get("hamsterId", 0))
        self.token = resp.get("token", "")
        if resp.get("hamsterName"):
            self.login_name = resp["hamsterName"]
        if not self.token:
            raise ChomikError("Auth: serwer nie zwrócił tokenu (złe dane?)")
        return resp

    def logout(self):
        if self.token:
            try:
                self._action("Logout", f"<token>{escape(self.token)}</token>")
            finally:
                self.token = ""

    def folders(self, folder_id=0):
        resp = self._action(
            "Folders",
            f"<token>{escape(self.token)}</token>"
            f"<hamsterId>{self.hamster_id}</hamsterId>"
            f"<folderId>{folder_id}</folderId><depth>2</depth>",
        )
        folder = resp.get("folder", {})
        folders = folder.get("folders", {}) if isinstance(folder, dict) else {}
        entries = folders.get("FolderInfo", []) if isinstance(folders, dict) else []
        if isinstance(entries, dict):
            entries = [entries]
        return entries

    def files(self, path="/"):
        # Download z id ścieżki zwraca listę plików folderu (własne konto).
        ident = urllib.parse.quote_plus(
            f"/{self.login_name}{path}", safe="()/"
        ).replace("%", "*")
        resp = self._action(
            "Download",
            f"<token>{escape(self.token)}</token>"
            "<sequence><stamp>0</stamp><part>0</part><count>1</count></sequence>"
            "<disposition>download</disposition>"
            f"<list><DownloadReqEntry><id>{escape(ident)}</id>"
            "<agreementInfo><AgreementInfo><name>own</name></AgreementInfo>"
            "</agreementInfo></DownloadReqEntry></list>",
        )
        return self._file_entries(resp)

    @staticmethod
    def _file_entries(resp):
        lst = resp.get("list", {})
        folder = lst.get("DownloadFolder", {}) if isinstance(lst, dict) else {}
        files = folder.get("files", {}) if isinstance(folder, dict) else {}
        entries = files.get("FileEntry", []) if isinstance(files, dict) else []
        if isinstance(entries, dict):
            entries = [entries]
        return entries

    def download_url(self, file_id):
        resp = self._action(
            "Download",
            f"<token>{escape(self.token)}</token>"
            "<sequence><stamp>0</stamp><part>0</part><count>1</count></sequence>"
            "<disposition>download</disposition>"
            f"<list><DownloadReqEntry><id>{escape(str(file_id))}</id>"
            "<agreementInfo><AgreementInfo><name>own</name></AgreementInfo>"
            "</agreementInfo></DownloadReqEntry></list>",
        )
        entries = self._file_entries(resp)
        for entry in entries:
            if entry.get("url"):
                return entry
        raise ChomikError("Download: brak URL-a (plik niedostępny / płatny?)")

    def upload(self, filepath, folder_id=0):
        name = os.path.basename(filepath)
        resp = self._action(
            "UploadToken",
            f"<token>{escape(self.token)}</token>"
            f"<folderId>{folder_id}</folderId>"
            f"<fileName>{escape(name)}</fileName>",
        )
        key, stamp, server = resp["key"], resp["stamp"], resp["server"]
        boundary = "----chomikbox" + uuid.uuid4().hex
        fields = [
            ("chomik_id", str(self.hamster_id)),
            ("folder_id", str(folder_id)),
            ("key", key),
            ("time", stamp),
            ("client", f"ChomikBox-{CLIENT_VERSION}"),
            ("locale", "PL"),
        ]
        with open(filepath, "rb") as fh:
            data = fh.read()
        body = b""
        for field, value in fields:
            body += (
                f"--{boundary}\r\nContent-Disposition: form-data; "
                f'name="{field}"\r\n\r\n{value}\r\n'
            ).encode()
        body += (
            f"--{boundary}\r\nContent-Disposition: form-data; "
            f'name="file"; filename="{name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            f"https://{server}/file/",
            data=body,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "User-Agent": "Mozilla/5.0",
            },
        )
        with urllib.request.urlopen(req, timeout=3600) as resp_http:
            root = ET.fromstring(resp_http.read())
        if root.attrib.get("res") != "1":
            raise ChomikError(
                f"Upload: {root.attrib.get('errorMessage', root.attrib)}"
            )
        return root.attrib.get("fileid", "")


def credentials(args):
    login = args.login or os.environ.get("CHOMIKUJ_LOGIN") or input("Login chomikuj.pl: ")
    password = os.environ.get("CHOMIKUJ_PASSWORD") or getpass.getpass("Hasło: ")
    return login, password


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="chomikbox",
        description="Natywny klient ChomikBox (chomikuj.pl) dla Linuxa/Nixa. "
        "Login: --login albo CHOMIKUJ_LOGIN, hasło: CHOMIKUJ_PASSWORD albo prompt.",
    )
    parser.add_argument("--login", help="login do chomikuj.pl")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("login-test", help="sprawdź logowanie")
    p_ls = sub.add_parser("ls", help="lista folderów i plików")
    p_ls.add_argument("path", nargs="?", default="/", help="ścieżka, np. /prywatne/")
    p_ls.add_argument("--folder-id", type=int, default=0)
    p_up = sub.add_parser("upload", help="wgraj własny plik")
    p_up.add_argument("file")
    p_up.add_argument("--folder-id", type=int, default=0)
    p_dl = sub.add_parser("download", help="pobierz własny plik po id z ls")
    p_dl.add_argument("file_id")
    p_dl.add_argument("-o", "--output", help="plik docelowy")
    args = parser.parse_args(argv)

    login, password = credentials(args)
    box = ChomikBox(login, password)
    try:
        box.login()
        if args.cmd == "login-test":
            print(f"OK: zalogowano jako {box.login_name} (id {box.hamster_id})")
        elif args.cmd == "ls":
            for folder in box.folders(args.folder_id):
                print(f"[folder {folder.get('id')}] {folder.get('name')}/")
            try:
                for entry in box.files(args.path):
                    print(
                        f"[plik {entry.get('id')}] {entry.get('name')} "
                        f"({entry.get('size')} B)"
                    )
            except ChomikError as exc:
                print(f"(pliki: {exc})", file=sys.stderr)
        elif args.cmd == "upload":
            file_id = box.upload(args.file, args.folder_id)
            print(f"Wgrano {args.file} -> fileid {file_id}")
        elif args.cmd == "download":
            entry = box.download_url(args.file_id)
            out = args.output or entry.get("name") or f"chomik-{args.file_id}"
            urllib.request.urlretrieve(entry["url"], out)
            print(f"Pobrano -> {out}")
    except ChomikError as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    finally:
        box.logout()
    return 0


if __name__ == "__main__":
    sys.exit(main())
