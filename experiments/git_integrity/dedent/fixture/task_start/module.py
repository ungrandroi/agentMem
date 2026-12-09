def render(lines, prepend, append):
    lines = [prepend] + lines + [append]
    return [line[2:] for line in lines]
