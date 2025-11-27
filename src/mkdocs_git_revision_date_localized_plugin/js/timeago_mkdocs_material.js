// Script to ensure timeago keeps working when
// used with mkdocs-material's instant loading feature

function getLocale(element) {
    return element.getAttribute('data-locale') || 
           element.getAttribute('lang') || 
           undefined;
}

if (typeof document$ !== "undefined") {
    document$.subscribe(function() {
        var nodes = document.querySelectorAll('.timeago');
        if (nodes.length > 0) {
            var locale = getLocale(nodes[0]);
            timeago.render(nodes, locale);
        }
    })
} else {
    var nodes = document.querySelectorAll('.timeago');
    if (nodes.length > 0) {
        var locale = getLocale(nodes[0]);
        timeago.render(nodes, locale);
    }
}
