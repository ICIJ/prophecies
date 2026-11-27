import string
import urllib.parse

import _string


def get_item(obj, key):
    if isinstance(obj, dict):
        return obj.get(str(key), '')
    if isinstance(obj, list):
        try:
            index = int(key)
            return obj[index]
        except (ValueError, IndexError):
            return ''
    return ''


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
            obj = get_item(obj, key)
        return obj, first
