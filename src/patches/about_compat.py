import os
from functools import cache, wraps


@cache
def apply():
    from ok.ui.qt.about.AboutTab import AboutSection, AboutTab
    from ok.ui.qt.util.pyappify_startup import DISABLE_PYAPPIFY_ENV

    from src import update_config
    from src.patches.about_update import _keep_project, _notes_locale
    from src.ui.i18n import tr

    os.environ[DISABLE_PYAPPIFY_ENV] = '1'
    original_init = AboutTab.__init__
    original_projects = AboutTab._other_projects

    def projects(config):
        return [item for item in original_projects(config) if _keep_project(item['url'])]

    @wraps(original_init)
    def init(self, config, pyappify_module=None, exit_event=None, parent=None):
        from src.ui.ReleaseNotes import ReleaseNotes

        options = dict(config)
        locale = _notes_locale()
        if links := options.get('links'):
            fallback = 'default' if locale.startswith('zh') else 'en_US'
            options['links'] = {'default': links.get(locale) or links.get(fallback) or links.get('default', {})}
        if about := options.get('about'):
            options['about'] = tr(about)
        original_init(self, options, pyappify_module, exit_event, parent)

        version = options.get('version')
        if update_config.is_development_build(version):
            self.version_label.setText(tr('开发版本'))
            version = 'dev'
        self.changelog = ReleaseNotes(version, locale, None)
        notes = AboutSection(tr('更新日志'), self.changelog)
        self.sections.insert(0, notes)
        self.vBoxLayout.insertWidget(1, notes)

    AboutTab._other_projects = staticmethod(projects)
    AboutTab.__init__ = init
