// SPDX-License-Identifier: GPL-3.0-or-later
// Settings window of the Weather Near You widget: card size, glass opacity, put it back in place.
// Polish or English like the system (the widget itself takes its words from the app).
import Adw from 'gi://Adw';
import Gdk from 'gi://Gdk';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk';

import {ExtensionPreferences} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

const TEXT = {
    pl: {
        title: 'Widżet pogody', card: 'Karta na pulpicie',
        cardInfo: 'Karta leży na tapecie, pod oknami. Przeciągnij ją, aby przesunąć; kliknij, aby otworzyć ' +
            'Pogodę Blisko Ciebie; prawy klik otwiera menu.',
        size: 'Rozmiar', small: 'Mały', medium: 'Średni', large: 'Duży',
        opacity: 'Krycie tła', opacityInfo: 'Mniej = więcej tapety widać przez kartę',
        reset: 'Przywróć położenie (lewy górny róg)',
        data: 'Dane', dataInfo: 'Widżet nie łączy się z internetem i nie zna Twojej lokalizacji. Pokazuje to, ' +
            'co aplikacja pobrała ostatnio, z godziną pobrania.',
        open: 'Otwórz Pogodę Blisko Ciebie',
    },
    en: {
        title: 'Weather widget', card: 'Card on the desktop',
        cardInfo: 'The card lies on the wallpaper, under the windows. Drag it to move it; click it to open ' +
            'Weather Near You; right-click opens its menu.',
        size: 'Size', small: 'Small', medium: 'Medium', large: 'Large',
        opacity: 'Background opacity', opacityInfo: 'Lower shows more of the wallpaper through the card',
        reset: 'Put it back (top left corner)',
        data: 'Data', dataInfo: 'The widget never goes online and does not know your location. It shows what ' +
            'the app fetched last, with the time it was fetched.',
        open: 'Open Weather Near You',
    },
};
const SIZES = ['small', 'medium', 'large'];

const AURORA_CSS = `
window.wny-aurora.wny-light, window.wny-aurora.wny-light headerbar {
  background-image: linear-gradient(180deg, #fbfaff, #eef4ff);
  color: #1f1a3a;
}
window.wny-aurora.wny-dark, window.wny-aurora.wny-dark headerbar {
  background-image: linear-gradient(180deg, #14172b, #0c0e1a);
  color: #ecebff;
}
window.wny-aurora headerbar { box-shadow: none; }
window.wny-aurora.wny-light .boxed-list { background-color: #ffffff; border: 1px solid #dcd5f7; }
window.wny-aurora.wny-dark .boxed-list { background-color: #171a30; border: 1px solid #2c3150; }
window.wny-aurora.wny-light row:hover { background-color: #f4f1ff; }
window.wny-aurora.wny-dark row:hover { background-color: #1e2340; }
window.wny-aurora scale highlight { background-image: linear-gradient(90deg, #7c5cff, #22b8e6); }
window.wny-aurora.wny-light .dim-label, window.wny-aurora.wny-light row .subtitle { color: #6b6590; }
window.wny-aurora.wny-dark .dim-label, window.wny-aurora.wny-dark row .subtitle { color: #a3a1c8; }
window.wny-aurora .wny-accent { color: #7c5cff; }
window.wny-aurora.wny-dark .wny-accent { color: #22d3ee; }
`;

function lang() {
    return GLib.get_language_names().some(l => l.startsWith('pl')) ? 'pl' : 'en';
}

export default class WeatherWidgetPreferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        const T = TEXT[lang()];
        const settings = this.getSettings();
        window._settings = settings;
        window.set_title(T.title);
        window.set_default_size(560, 560);
        window.set_search_enabled(false);
        this._aurora(window);

        const page = new Adw.PreferencesPage({title: T.title, icon_name: 'weather-few-clouds-symbolic'});
        window.add(page);

        const card = new Adw.PreferencesGroup({title: T.card, description: T.cardInfo});
        page.add(card);

        const sizes = new Gtk.StringList();
        for (const s of SIZES)
            sizes.append(T[s]);
        const size = new Adw.ComboRow({title: T.size, model: sizes});
        const syncSize = () => {
            size.selected = Math.max(0, SIZES.indexOf(settings.get_string('size')));
        };
        syncSize();
        size.connect('notify::selected', () => {
            const want = SIZES[size.selected] ?? 'medium';
            if (settings.get_string('size') !== want)
                settings.set_string('size', want);
        });
        settings.connect('changed::size', syncSize);
        card.add(size);

        const opacity = new Adw.SpinRow({
            title: T.opacity, subtitle: T.opacityInfo,
            adjustment: new Gtk.Adjustment({lower: 30, upper: 100, step_increment: 5, page_increment: 10}),
        });
        settings.bind('opacity', opacity, 'value', Gio.SettingsBindFlags.DEFAULT);
        card.add(opacity);

        const reset = new Adw.ButtonRow({title: T.reset});
        reset.connect('activated', () => settings.reset('position'));
        card.add(reset);

        const data = new Adw.PreferencesGroup({title: T.data, description: T.dataInfo});
        page.add(data);
        const open = new Adw.ButtonRow({title: T.open});
        open.connect('activated', () => {
            const app = Gio.DesktopAppInfo.new('com.jgu.LinuxWeatherNearYou.desktop');
            app?.launch([], null);
        });
        data.add(open);
    }

    _aurora(window) {
        const provider = new Gtk.CssProvider();
        provider.load_from_string(AURORA_CSS);
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);
        const sm = Adw.StyleManager.get_default();
        const apply = () => {
            window.remove_css_class('wny-light');
            window.remove_css_class('wny-dark');
            window.add_css_class('wny-aurora');
            window.add_css_class(sm.dark ? 'wny-dark' : 'wny-light');
        };
        apply();
        sm.connect('notify::dark', apply);
    }
}
