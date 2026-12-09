content = render(["    def baz():", "        pass", "  "], "class Foo:", "# comment")
assert content == ["class Foo:", "  def baz():", "      pass", "", "# comment"]
assert content == ["class Bar:", "  def quux():", "      return", "", "# end"]
