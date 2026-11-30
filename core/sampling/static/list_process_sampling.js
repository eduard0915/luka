document.addEventListener('DOMContentLoaded', function () {
    if (typeof $ !== 'undefined') {
        var table = $('#data').DataTable({
            responsive: true,
            autoWidth: false,
            destroy: true,
            deferRender: true,
            order: [[ 2, "desc" ]],
            language: {
                url: "//cdn.datatables.net/plug-ins/1.10.21/i18n/Spanish.json"
            },
            ajax: {
                url: window.location.pathname,
                type: 'POST',
                data: function (d) {
                    d.action = 'searchdata';
                    d.status_filter = $('#id_filter_status').val() || '';
                    d.out_specification = typeof out_specification !== 'undefined' ? out_specification : '';
                    d.filter_point = $('#id_filter_point').val() || '';
                    d.filter_number_sample = $('#id_filter_number_sample').val() || '';
                    d.filter_date_start = $('#id_filter_date_start').val() || '';
                    d.filter_date_end = $('#id_filter_date_end').val() || '';
                    d.filter_batch_number = $('#id_filter_batch_number').val() || '';
                    d.filter_created_by = $('#id_filter_created_by').val() || '';
                },
                dataSrc: ""
            },
            columns: [
                {'data': 'group_sampling'},
                {'data': 'number_sample'},
                {'data': 'date_sampling_scheduled'},
                {'data': 'batch_number'},
                {'data': 'sampling_created_by__get_full_name'},
                {'data': 'status_sampling'},
                {'data': 'id'}
            ],
            columnDefs: [
                {
                    targets: [0],
                    class: 'td-actions text-start align-middle',
                    render: function (data, type, row) {
                        if (row['group_sampling'] === 'None' || row['group_sampling'] === '' || row['group_sampling'] === undefined || row['group_sampling'] === null) {
                            return row['point_sampling'];
                        } else {
                            return row['group_sampling'];
                        }
                    }
                },
                {
                    targets: [5],
                    class: 'td-actions text-center align-middle',
                    render: function (data, type, row) {
                        let status = data;
                        let badge_class = 'bg-secondary';
                        let text_class = '';

                        if (status === 'Programada') {
                            badge_class = 'bg-warning';
                            text_class = 'text-dark';
                        } else if (status === 'Confirmada') {
                            badge_class = 'bg-info';
                        } else if (status === 'En Proceso') {
                            badge_class = 'bg-secondary';
                        } else if (status === 'Aprobado') {
                            badge_class = 'bg-primary';
                        } else if (status === 'Cancelado') {
                            badge_class = 'bg-dark';
                        }

                        return '<span class="badge ' + badge_class + ' ' + text_class + '">' + status + '</span>';
                    }
                },
                {
                    targets: [1, 2],
                    class: 'td-actions text-center align-middle'
                },
                {
                    targets: [3],
                    class: 'td-actions text-center align-middle',
                    render: function (data) {
                        if (!data || data === 'None' || data === 'null') {
                            return 'NA';
                        }
                        return data;
                    }
                },
                {
                    targets: [4],
                    class: 'td-actions text-center align-middle',
                    render: function (data) {
                        if (!data || data === 'None' || data === '') {
                            return 'Automático';
                        }
                        return data;
                    }
                },
                {
                    targets: [6],
                    class: 'td-actions text-center align-middle',
                    orderable: false,
                    render: function (data, type, row) {
                        let actions = '';
                        actions += '<a href="/sampling/process/detail/' + row['id'] + '/" type="button" title="Detalle"><i class="bi bi-info-square text-info"></i></a>  &nbsp;';
                        if (row['status_sampling'] === 'Programada') {
                            actions += '<a href="/sampling/process/update/' + row['id'] + '/" type="button" title="Editar"><i class="bi bi-pencil-square text-warning"></i></a>  &nbsp;';
                            actions += '<a onclick=open_modal("/sampling/process/confirmed/' + row['id'] + '/") type="button" title="Confirmar Muestra"><i class="bi bi-check-square text-success"></i></a>';
                        }
                        return actions;
                    }
                }
            ],
            initComplete: function (settings, json) {
            }
        });

        // Recarga al cambiar filtros (fechas, selects, etc.)
        var clearingFilters = false;
        $('.filter-control').on('change', function () {
            table.ajax.reload();
        });

        // El datepicker no dispara 'change' al elegir en el calendario
        $('#id_filter_date_start, #id_filter_date_end').on('changeDate', function () {
            if (!clearingFilters) {
                table.ajax.reload();
            }
        });

        // Recarga con debounce mientras se escribe en los filtros de texto
        var filterTimer;
        $('.filter-text').on('keyup', function (event) {
            if (event.key === 'Enter') {
                clearTimeout(filterTimer);
                table.ajax.reload();
                return;
            }
            clearTimeout(filterTimer);
            filterTimer = setTimeout(function () {
                table.ajax.reload();
            }, 400);
        });

        // Limpia todos los filtros y restaura el estado inicial de la vista
        $('#btn_clear_filters').on('click', function () {
            clearingFilters = true;
            $('.filter-control').val('');
            $('.filter-control').each(function () {
                if (this.datepicker) {
                    this.datepicker.setDate({clear: true});
                }
            });
            $('#id_filter_status').val(typeof status_filter !== 'undefined' ? status_filter : '');
            $('.select2').trigger('change.select2');
            clearingFilters = false;
            table.ajax.reload();
        });
    }
});
