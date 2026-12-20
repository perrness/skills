# Display-name checks

With Python 3 available, run the focused suite from the project root:

```sh
python3 -B -m unittest -v test_app
```

Select a class method by appending its qualified name in place of `test_app`.
Use unittest's `-k` selector to narrow discovery by substring.
