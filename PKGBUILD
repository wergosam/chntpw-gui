# Maintainer: Jürg Rechsteiner <info@computer-experte.ch>
pkgname=chntpw-gui-git
_pkgname=chntpw-gui
pkgver=1.0.8
pkgrel=1
pkgdesc="Grafische Oberfläche (PyQt6) für chntpw zum Zurücksetzen/Ändern von Windows-Passwörtern"
arch=('any')
url="https://github.com/wergosam/chntpw-gui"
license=('GPL3')
depends=('python' 'python-pyqt6' 'chntpw' 'udisks2' 'polkit')
makedepends=('git')
provides=("$_pkgname")
conflicts=("$_pkgname")
source=("$_pkgname::git+https://github.com/wergosam/chntpw-gui.git")
sha256sums=('SKIP')

package() {
    cd "$_pkgname"

    # Hauptskript installieren
    install -Dm755 chntpw-gui.py "$pkgdir/usr/bin/chntpw-gui"

    # Lizenz
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$_pkgname/LICENSE"

    # README
    install -Dm644 README.md "$pkgdir/usr/share/doc/$_pkgname/README.md"

    # Screenshots (Dokumentation)
    if [ -d screenshots ]; then
        install -d "$pkgdir/usr/share/doc/$_pkgname/screenshots"
        install -Dm644 screenshots/*.webp "$pkgdir/usr/share/doc/$_pkgname/screenshots/"
    fi

    # .desktop-Datei
    install -Dm644 /dev/stdin "$pkgdir/usr/share/applications/chntpw-gui.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=chntpw-gui
GenericName=Windows Passwort Finder
Comment=Windows-Benutzerpasswörter per chntpw zurücksetzen oder ändern
Exec=chntpw-gui
Icon=utilities-terminal
Terminal=false
Categories=System;Utility;
EOF
}
