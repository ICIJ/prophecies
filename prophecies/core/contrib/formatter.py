import string
import urllib.parse

import _string

from prophecies.core.contrib.namespace import get_path


class URLEncodedFormatter(string.Formatter):

    def format_field(self, value, spec):
        if spec.endswith('u'):
            value = urllib.parse.quote(value)
            spec = spec[:-1] + 's'
        return super().format_field(value, spec)

    def get_value(self, *kwarg):
        try:
            return super().get_value(*kwarg)
        except KeyError:
            return ''

    def get_field(self, field_name, args, kwargs):
        first, rest = _string.formatter_field_name_split(field_name)
        obj = self.get_value(first, args, kwargs)
        for _, key in rest:
            try:
                obj = get_path(obj, key, '')
            except ValueError:
                obj = ''
        return obj, first
