function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function getCSRFToken() {
    return getCookie('csrftoken');
}

function message_error(obj) {
    const $container = $('.errormsg').find('.errors').empty();
    if (typeof (obj) === 'object') {
        const $list = $('<ul>').css('text-align', 'left');
        $.each(obj, function (key, value) {
            $list.append($('<li>').text(key + ': ' + value));
        });
        $container.append($list);
    } else {
        $container.append($('<p>').text(obj));
    }
    $('.errormsg').show();
}