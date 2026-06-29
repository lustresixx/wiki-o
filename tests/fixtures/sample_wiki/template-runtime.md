# Template Runtime

Use `context.user` to access user data in templates.

If old templates use `{{ user.name }}`, rendering may fail with `Variable "user" is not defined`.

## Correct Example

```handlebars
{{ context.user.name }}
```
